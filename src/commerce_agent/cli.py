import argparse
from dataclasses import replace
import json
from pathlib import Path
import zipfile

import httpx

from .config import ROOT, Settings
from .ingest import FILES, demo_csvs, import_olist, metadata


def download_olist(destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / "olist.zip"
    url = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=45) as response:
            response.raise_for_status()
            with archive.open("wb") as handle:
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > 200_000_000:
                        raise ValueError("下载超过预期大小，请手动检查数据源")
                    handle.write(chunk)
        if not zipfile.is_zipfile(archive):
            raise ValueError("Kaggle 返回的内容不是ZIP，可能需要登录")
        with zipfile.ZipFile(archive) as zf:
            for filename, _ in FILES.values():
                matches = [name for name in zf.namelist() if Path(name).name == filename]
                if len(matches) != 1:
                    raise ValueError(f"下载包中缺少或重复文件 {filename}")
                member = zf.getinfo(matches[0])
                if member.file_size > 100_000_000:
                    raise ValueError("CSV大小超出预期")
                # Extract approved filenames only, avoiding path traversal.
                (destination / filename).write_bytes(zf.read(member))
        archive.unlink()
        return {"directory": str(destination), "files": [x[0] for x in FILES.values()]}
    except Exception as exc:
        raise RuntimeError("自动下载未成功。请在 https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce "
                           f"登录下载并解压，再运行 import。原因类型：{type(exc).__name__}") from exc


def main():
    parser = argparse.ArgumentParser(description="电商经营分析 Agent")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--demo", action="store_true", help="明确使用离线规则模型；不调用真实LLM")
    subs = parser.add_subparsers(dest="command", required=True)
    download = subs.add_parser("download", help="尝试从Kaggle公开端点下载五个CSV")
    download.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    ingest = subs.add_parser("import", help="校验并导入Olist五表")
    ingest.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    subs.add_parser("demo-data", help="只在指定独立数据目录生成小型人工数据")
    subs.add_parser("data-info")
    analyze = subs.add_parser("analyze")
    analyze.add_argument("question")
    analyze.add_argument("--variant", choices=["verified", "baseline", "compiled", "v2"], default="verified")
    follow = subs.add_parser("follow")
    follow.add_argument("run_id")
    follow.add_argument("question")
    resume = subs.add_parser("resume")
    resume.add_argument("run_id")
    resume.add_argument("answer")
    evaluation = subs.add_parser("evaluate")
    evaluation.add_argument("--split", choices=["dev", "holdout"], default="dev")
    evaluation.add_argument("--variant", choices=["both", "verified", "baseline"], default="both")
    evaluation.add_argument("--limit", type=int)
    evaluation.add_argument("--cases", type=Path, default=ROOT / "evaluation" / "cases.json")
    args = parser.parse_args()
    settings = Settings.load()
    if args.data_dir:
        settings = replace(settings, data_dir=args.data_dir.resolve())
    if args.demo:
        settings = replace(settings, mode="demo")
    if args.command == "download":
        result = download_olist(args.raw_dir)
    elif args.command == "import":
        result = import_olist(args.raw_dir, settings.warehouse)
    elif args.command == "demo-data":
        if args.data_dir is None:
            parser.error("demo-data 必须显式指定 --data-dir，防止覆盖真实数据")
        if settings.warehouse.exists():
            parser.error("目标已有数据库，请选择新的演示数据目录")
        raw = demo_csvs(settings.data_dir / "raw")
        result = import_olist(raw, settings.warehouse, source_kind="synthetic_fixture")
    elif args.command == "data-info":
        result = metadata(settings.warehouse)
    else:
        from .service import AnalysisService
        service = AnalysisService(settings)
        try:
            if args.command == "analyze":
                result = service.create(args.question, args.variant)
            elif args.command == "follow":
                result = service.follow(args.run_id, args.question)
            elif args.command == "resume":
                result = service.resume(args.run_id, args.answer)
            else:
                from .evaluate import evaluate
                variants = ["verified", "baseline"] if args.variant == "both" else [args.variant]
                path, payload = evaluate(service, args.cases, ROOT / "artifacts" / "evaluations",
                                         split=args.split, variants=variants, limit=args.limit)
                result = {"report": str(path), "summary": payload["summary"]}
        finally:
            service.close()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
