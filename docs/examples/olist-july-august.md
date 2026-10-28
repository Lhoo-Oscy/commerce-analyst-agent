# 电商经营分析报告

问题：比较2018年7月和2018年8月的成交商品金额、订单量和客单价，并按品类和地区分析金额变化。

2018-08 相对 2018-07：成交商品金额下降 29,376.82 BRL；成交订单量上升 192 笔；客单价下降 8.89 BRL/笔。

## 分析口径

时间按下单日期，结束日期不包含在区间；金额单位 BRL，不含运费。

```json
{
  "action": "analyze",
  "message": "比较2018-07与2018-08（按下单日期，含首尾：7月1日–8月1日、8月1日–9月1日）的GMV、订单量、客单价，并按品类与州（地区）拆分GMV变化。注意：数据快照最大下单日为2018-08-29，故2018年8月不完整（仅至8月29日），8月金额与订单量偏低，环比变化需谨慎解读。品类金额用v_items去重订单口径的price_cents汇总，订单/客单价用v_orders；品类订单数重叠不可相加。金额不在SQL中过早ROUND。",
  "spec": {
    "periods": [
      {
        "label": "2018-07",
        "start": "2018-07-01",
        "end": "2018-08-01"
      },
      {
        "label": "2018-08",
        "start": "2018-08-01",
        "end": "2018-09-01"
      }
    ],
    "metrics": [
      "gmv",
      "orders",
      "aov"
    ],
    "dimension": "total",
    "states": [],
    "categories": []
  },
  "dimensions": [
    "total",
    "category",
    "state"
  ]
}
```

- 2018-07 · 全部 · 成交商品金额：**867,953.46 BRL** [q1 / 2018-07 / 全部]
- 2018-08 · 全部 · 成交商品金额：**838,576.64 BRL** [q1 / 2018-08 / 全部]
- 2018-07 · 全部 · 成交订单量：**6159 笔** [q1 / 2018-07 / 全部]
- 2018-08 · 全部 · 成交订单量：**6351 笔** [q1 / 2018-08 / 全部]
- 2018-07 · 全部 · 客单价：**140.92 BRL/笔** [q1 / 2018-07 / 全部]
- 2018-08 · 全部 · 客单价：**132.04 BRL/笔** [q1 / 2018-08 / 全部]
- 2018-08 · health_beauty · 成交商品金额：**119,391.01 BRL** [q2 / 2018-08 / health_beauty]
- 2018-07 · watches_gifts · 成交商品金额：**95,164.79 BRL** [q2 / 2018-07 / watches_gifts]
- 2018-08 · bed_bath_table · 成交商品金额：**60,891.09 BRL** [q2 / 2018-08 / bed_bath_table]
- 2018-07 · SP · 成交商品金额：**321,647.25 BRL** [q3 / 2018-07 / SP]
- 2018-08 · SP · 成交商品金额：**387,733.71 BRL** [q3 / 2018-08 / SP]
- 2018-08 · RJ · 成交商品金额：**93,770.55 BRL** [q3 / 2018-08 / RJ]

## 期间变化

|查询|分组|指标|前期|本期|变化|
|---|---|---|---|---|---|
|q1|全部|成交商品金额|867,953.46 BRL|838,576.64 BRL|-29,376.82 BRL|
|q1|全部|成交订单量|6159 笔|6351 笔|192 笔|
|q1|全部|客单价|140.92 BRL/笔|132.04 BRL/笔|-8.89 BRL/笔|
|q2|agro_industry_and_commerce|成交商品金额|6,669.82 BRL|5,021.09 BRL|-1,648.73 BRL|
|q2|air_conditioning|成交商品金额|2,657.86 BRL|3,556.90 BRL|899.04 BRL|
|q2|art|成交商品金额|1,843.20 BRL|1,481.39 BRL|-361.81 BRL|
|q2|arts_and_craftmanship|成交商品金额|654.57 BRL|901.76 BRL|247.19 BRL|
|q2|audio|成交商品金额|2,062.64 BRL|2,069.40 BRL|6.76 BRL|
|q2|auto|成交商品金额|43,466.79 BRL|45,032.58 BRL|1,565.79 BRL|
|q2|baby|成交商品金额|21,834.12 BRL|21,266.57 BRL|-567.55 BRL|
|q2|bed_bath_table|成交商品金额|54,405.23 BRL|60,891.09 BRL|6,485.86 BRL|
|q2|books_general_interest|成交商品金额|4,077.45 BRL|1,564.78 BRL|-2,512.67 BRL|
|q2|books_imported|成交商品金额|357.79 BRL|749.00 BRL|391.21 BRL|
|q2|books_technical|成交商品金额|1,994.93 BRL|1,483.79 BRL|-511.14 BRL|
|q2|christmas_supplies|成交商品金额|509.56 BRL|529.37 BRL|19.81 BRL|
|q2|cine_photo|成交商品金额|1,178.54 BRL|595.29 BRL|-583.25 BRL|
|q2|computers|成交商品金额|11,239.00 BRL|8,711.50 BRL|-2,527.50 BRL|
|q2|computers_accessories|成交商品金额|41,063.31 BRL|40,052.64 BRL|-1,010.67 BRL|
|q2|consoles_games|成交商品金额|8,519.11 BRL|4,381.31 BRL|-4,137.80 BRL|
|q2|construction_tools_construction|成交商品金额|15,237.47 BRL|22,917.16 BRL|7,679.69 BRL|
|q2|construction_tools_lights|成交商品金额|7,249.61 BRL|8,212.53 BRL|962.92 BRL|
|q2|construction_tools_safety|成交商品金额|1,888.95 BRL|3,970.22 BRL|2,081.27 BRL|
|q2|cool_stuff|成交商品金额|21,152.01 BRL|15,794.89 BRL|-5,357.12 BRL|
|q2|costruction_tools_garden|成交商品金额|1,922.66 BRL|3,688.76 BRL|1,766.10 BRL|
|q2|costruction_tools_tools|成交商品金额|5,501.20 BRL|1,255.77 BRL|-4,245.43 BRL|
|q2|diapers_and_hygiene|成交商品金额|121.00 BRL|231.89 BRL|110.89 BRL|
|q2|drinks|成交商品金额|1,260.17 BRL|1,423.26 BRL|163.09 BRL|
|q2|dvds_blu_ray|成交商品金额|83.99 BRL|8.90 BRL|-75.09 BRL|
|q2|electronics|成交商品金额|9,270.95 BRL|10,739.57 BRL|1,468.62 BRL|
|q2|fashio_female_clothing|成交商品金额|0.00 BRL|129.97 BRL|129.97 BRL|
|q2|fashion_bags_accessories|成交商品金额|6,071.07 BRL|8,127.53 BRL|2,056.46 BRL|
|q2|fashion_male_clothing|成交商品金额|208.70 BRL|381.69 BRL|172.99 BRL|
|q2|fashion_shoes|成交商品金额|820.19 BRL|471.30 BRL|-348.89 BRL|
|q2|fashion_sport|成交商品金额|0.00 BRL|69.90 BRL|69.90 BRL|
|q2|fashion_underwear_beach|成交商品金额|109.80 BRL|160.00 BRL|50.20 BRL|
|q2|fixed_telephony|成交商品金额|9,319.39 BRL|2,724.17 BRL|-6,595.22 BRL|
|q2|flowers|成交商品金额|47.99 BRL|0.00 BRL|-47.99 BRL|
|q2|food|成交商品金额|3,378.17 BRL|8,174.18 BRL|4,796.01 BRL|
|q2|food_drink|成交商品金额|778.73 BRL|1,028.61 BRL|249.88 BRL|
|q2|furniture_bedroom|成交商品金额|1,386.90 BRL|2,197.00 BRL|810.10 BRL|
|q2|furniture_decor|成交商品金额|45,393.59 BRL|41,168.55 BRL|-4,225.04 BRL|
|q2|furniture_living_room|成交商品金额|6,706.64 BRL|5,223.34 BRL|-1,483.30 BRL|
|q2|furniture_mattress_and_upholstery|成交商品金额|129.90 BRL|0.00 BRL|-129.90 BRL|
|q2|garden_tools|成交商品金额|25,639.88 BRL|16,314.70 BRL|-9,325.18 BRL|
|q2|health_beauty|成交商品金额|103,524.22 BRL|119,391.01 BRL|15,866.79 BRL|
|q2|home_appliances|成交商品金额|5,173.03 BRL|6,443.85 BRL|1,270.82 BRL|
|q2|home_appliances_2|成交商品金额|12,597.32 BRL|7,532.76 BRL|-5,064.56 BRL|
|q2|home_comfort_2|成交商品金额|38.70 BRL|0.00 BRL|-38.70 BRL|
|q2|home_confort|成交商品金额|2,906.48 BRL|2,241.28 BRL|-665.20 BRL|
|q2|home_construction|成交商品金额|6,700.25 BRL|6,286.16 BRL|-414.09 BRL|
|q2|housewares|成交商品金额|62,583.30 BRL|58,763.36 BRL|-3,819.94 BRL|
|q2|industry_commerce_and_business|成交商品金额|4,697.21 BRL|2,364.69 BRL|-2,332.52 BRL|
|q2|kitchen_dining_laundry_garden_furniture|成交商品金额|3,736.95 BRL|2,011.47 BRL|-1,725.48 BRL|
|q2|luggage_accessories|成交商品金额|5,821.72 BRL|6,599.75 BRL|778.03 BRL|
|q2|market_place|成交商品金额|186.78 BRL|949.27 BRL|762.49 BRL|
|q2|music|成交商品金额|849.30 BRL|497.81 BRL|-351.49 BRL|
|q2|musical_instruments|成交商品金额|7,871.93 BRL|10,519.34 BRL|2,647.41 BRL|
|q2|office_furniture|成交商品金额|13,225.28 BRL|6,758.87 BRL|-6,466.41 BRL|
|q2|party_supplies|成交商品金额|57.50 BRL|1,285.29 BRL|1,227.79 BRL|
|q2|perfumery|成交商品金额|20,645.97 BRL|24,839.74 BRL|4,193.77 BRL|
|q2|pet_shop|成交商品金额|19,343.85 BRL|24,608.07 BRL|5,264.22 BRL|
|q2|signaling_and_security|成交商品金额|3,785.19 BRL|1,825.59 BRL|-1,959.60 BRL|
|q2|small_appliances|成交商品金额|8,161.35 BRL|6,168.06 BRL|-1,993.29 BRL|
|q2|small_appliances_home_oven_and_coffee|成交商品金额|4,699.67 BRL|2,996.72 BRL|-1,702.95 BRL|
|q2|sports_leisure|成交商品金额|54,015.89 BRL|50,860.18 BRL|-3,155.71 BRL|
|q2|stationery|成交商品金额|17,217.19 BRL|15,445.65 BRL|-1,771.54 BRL|
|q2|telephony|成交商品金额|26,492.68 BRL|36,572.91 BRL|10,080.23 BRL|
|q2|toys|成交商品金额|17,022.00 BRL|16,923.75 BRL|-98.25 BRL|
|q2|unknown|成交商品金额|5,222.03 BRL|4,221.65 BRL|-1,000.38 BRL|
|q2|watches_gifts|成交商品金额|95,164.79 BRL|69,767.06 BRL|-25,397.73 BRL|
|q2|agro_industry_and_commerce|成交订单量|26 笔|14 笔|-12 笔|
|q2|air_conditioning|成交订单量|15 笔|17 笔|2 笔|
|q2|art|成交订单量|21 笔|18 笔|-3 笔|
|q2|arts_and_craftmanship|成交订单量|10 笔|9 笔|-1 笔|
|q2|audio|成交订单量|21 笔|24 笔|3 笔|
|q2|auto|成交订单量|324 笔|345 笔|21 笔|
|q2|baby|成交订单量|206 笔|201 笔|-5 笔|
|q2|bed_bath_table|成交订单量|511 笔|555 笔|44 笔|
|q2|books_general_interest|成交订单量|25 笔|34 笔|9 笔|
|q2|books_imported|成交订单量|5 笔|1 笔|-4 笔|
|q2|books_technical|成交订单量|26 笔|28 笔|2 笔|
|q2|christmas_supplies|成交订单量|8 笔|10 笔|2 笔|
|q2|cine_photo|成交订单量|7 笔|8 笔|1 笔|
|q2|computers|成交订单量|8 笔|10 笔|2 笔|
|q2|computers_accessories|成交订单量|381 笔|380 笔|-1 笔|
|q2|consoles_games|成交订单量|49 笔|53 笔|4 笔|
|q2|construction_tools_construction|成交订单量|98 笔|124 笔|26 笔|
|q2|construction_tools_lights|成交订单量|40 笔|56 笔|16 笔|
|q2|construction_tools_safety|成交订单量|15 笔|21 笔|6 笔|
|q2|cool_stuff|成交订单量|113 笔|116 笔|3 笔|
|q2|costruction_tools_garden|成交订单量|19 笔|19 笔|0 笔|
|q2|costruction_tools_tools|成交订单量|10 笔|14 笔|4 笔|
|q2|diapers_and_hygiene|成交订单量|3 笔|3 笔|0 笔|
|q2|drinks|成交订单量|16 笔|24 笔|8 笔|
|q2|dvds_blu_ray|成交订单量|1 笔|1 笔|0 笔|
|q2|electronics|成交订单量|142 笔|114 笔|-28 笔|
|q2|fashio_female_clothing|成交订单量|0 笔|2 笔|2 笔|
|q2|fashion_bags_accessories|成交订单量|74 笔|121 笔|47 笔|
|q2|fashion_male_clothing|成交订单量|5 笔|3 笔|-2 笔|
|q2|fashion_shoes|成交订单量|5 笔|3 笔|-2 笔|
|q2|fashion_sport|成交订单量|0 笔|1 笔|1 笔|
|q2|fashion_underwear_beach|成交订单量|2 笔|1 笔|-1 笔|
|q2|fixed_telephony|成交订单量|8 笔|10 笔|2 笔|
|q2|flowers|成交订单量|2 笔|0 笔|-2 笔|
|q2|food|成交订单量|59 笔|102 笔|43 笔|
|q2|food_drink|成交订单量|14 笔|16 笔|2 笔|
|q2|furniture_bedroom|成交订单量|7 笔|10 笔|3 笔|
|q2|furniture_decor|成交订单量|343 笔|341 笔|-2 笔|
|q2|furniture_living_room|成交订单量|49 笔|38 笔|-11 笔|
|q2|furniture_mattress_and_upholstery|成交订单量|1 笔|0 笔|-1 笔|
|q2|garden_tools|成交订单量|152 笔|120 笔|-32 笔|
|q2|health_beauty|成交订单量|699 笔|765 笔|66 笔|
|q2|home_appliances|成交订单量|78 笔|62 笔|-16 笔|
|q2|home_appliances_2|成交订单量|22 笔|14 笔|-8 笔|
|q2|home_comfort_2|成交订单量|2 笔|0 笔|-2 笔|
|q2|home_confort|成交订单量|23 笔|15 笔|-8 笔|
|q2|home_construction|成交订单量|57 笔|44 笔|-13 笔|
|q2|housewares|成交订单量|462 笔|549 笔|87 笔|
|q2|industry_commerce_and_business|成交订单量|13 笔|9 笔|-4 笔|
|q2|kitchen_dining_laundry_garden_furniture|成交订单量|20 笔|19 笔|-1 笔|
|q2|luggage_accessories|成交订单量|53 笔|62 笔|9 笔|
|q2|market_place|成交订单量|4 笔|8 笔|4 笔|
|q2|music|成交订单量|3 笔|6 笔|3 笔|
|q2|musical_instruments|成交订单量|32 笔|39 笔|7 笔|
|q2|office_furniture|成交订单量|62 笔|24 笔|-38 笔|
|q2|party_supplies|成交订单量|2 笔|14 笔|12 笔|
|q2|perfumery|成交订单量|168 笔|203 笔|35 笔|
|q2|pet_shop|成交订单量|138 笔|166 笔|28 笔|
|q2|signaling_and_security|成交订单量|19 笔|16 笔|-3 笔|
|q2|small_appliances|成交订单量|35 笔|23 笔|-12 笔|
|q2|small_appliances_home_oven_and_coffee|成交订单量|14 笔|17 笔|3 笔|
|q2|sports_leisure|成交订单量|410 笔|432 笔|22 笔|
|q2|stationery|成交订单量|168 笔|158 笔|-10 笔|
|q2|telephony|成交订单量|202 笔|240 笔|38 笔|
|q2|toys|成交订单量|148 笔|151 笔|3 笔|
|q2|unknown|成交订单量|50 笔|34 笔|-16 笔|
|q2|watches_gifts|成交订单量|507 笔|387 笔|-120 笔|
|q2|agro_industry_and_commerce|客单价|256.53 BRL/笔|358.65 BRL/笔|102.12 BRL/笔|
|q2|air_conditioning|客单价|177.19 BRL/笔|209.23 BRL/笔|32.04 BRL/笔|
|q2|art|客单价|87.77 BRL/笔|82.30 BRL/笔|-5.47 BRL/笔|
|q2|arts_and_craftmanship|客单价|65.46 BRL/笔|100.20 BRL/笔|34.74 BRL/笔|
|q2|audio|客单价|98.22 BRL/笔|86.23 BRL/笔|-12.00 BRL/笔|
|q2|auto|客单价|134.16 BRL/笔|130.53 BRL/笔|-3.63 BRL/笔|
|q2|baby|客单价|105.99 BRL/笔|105.80 BRL/笔|-0.19 BRL/笔|
|q2|bed_bath_table|客单价|106.47 BRL/笔|109.71 BRL/笔|3.25 BRL/笔|
|q2|books_general_interest|客单价|163.10 BRL/笔|46.02 BRL/笔|-117.08 BRL/笔|
|q2|books_imported|客单价|71.56 BRL/笔|749.00 BRL/笔|677.44 BRL/笔|
|q2|books_technical|客单价|76.73 BRL/笔|52.99 BRL/笔|-23.74 BRL/笔|
|q2|christmas_supplies|客单价|63.70 BRL/笔|52.94 BRL/笔|-10.76 BRL/笔|
|q2|cine_photo|客单价|168.36 BRL/笔|74.41 BRL/笔|-93.95 BRL/笔|
|q2|computers|客单价|1,404.88 BRL/笔|871.15 BRL/笔|-533.73 BRL/笔|
|q2|computers_accessories|客单价|107.78 BRL/笔|105.40 BRL/笔|-2.38 BRL/笔|
|q2|consoles_games|客单价|173.86 BRL/笔|82.67 BRL/笔|-91.19 BRL/笔|
|q2|construction_tools_construction|客单价|155.48 BRL/笔|184.82 BRL/笔|29.33 BRL/笔|
|q2|construction_tools_lights|客单价|181.24 BRL/笔|146.65 BRL/笔|-34.59 BRL/笔|
|q2|construction_tools_safety|客单价|125.93 BRL/笔|189.06 BRL/笔|63.13 BRL/笔|
|q2|cool_stuff|客单价|187.19 BRL/笔|136.16 BRL/笔|-51.02 BRL/笔|
|q2|costruction_tools_garden|客单价|101.19 BRL/笔|194.15 BRL/笔|92.95 BRL/笔|
|q2|costruction_tools_tools|客单价|550.12 BRL/笔|89.70 BRL/笔|-460.42 BRL/笔|
|q2|diapers_and_hygiene|客单价|40.33 BRL/笔|77.30 BRL/笔|36.96 BRL/笔|
|q2|drinks|客单价|78.76 BRL/笔|59.30 BRL/笔|-19.46 BRL/笔|
|q2|dvds_blu_ray|客单价|83.99 BRL/笔|8.90 BRL/笔|-75.09 BRL/笔|
|q2|electronics|客单价|65.29 BRL/笔|94.21 BRL/笔|28.92 BRL/笔|
|q2|fashion_bags_accessories|客单价|82.04 BRL/笔|67.17 BRL/笔|-14.87 BRL/笔|
|q2|fashion_male_clothing|客单价|41.74 BRL/笔|127.23 BRL/笔|85.49 BRL/笔|
|q2|fashion_shoes|客单价|164.04 BRL/笔|157.10 BRL/笔|-6.94 BRL/笔|
|q2|fashion_underwear_beach|客单价|54.90 BRL/笔|160.00 BRL/笔|105.10 BRL/笔|
|q2|fixed_telephony|客单价|1,164.92 BRL/笔|272.42 BRL/笔|-892.51 BRL/笔|
|q2|food|客单价|57.26 BRL/笔|80.14 BRL/笔|22.88 BRL/笔|
|q2|food_drink|客单价|55.62 BRL/笔|64.29 BRL/笔|8.66 BRL/笔|
|q2|furniture_bedroom|客单价|198.13 BRL/笔|219.70 BRL/笔|21.57 BRL/笔|
|q2|furniture_decor|客单价|132.34 BRL/笔|120.73 BRL/笔|-11.61 BRL/笔|
|q2|furniture_living_room|客单价|136.87 BRL/笔|137.46 BRL/笔|0.59 BRL/笔|
|q2|garden_tools|客单价|168.68 BRL/笔|135.96 BRL/笔|-32.73 BRL/笔|
|q2|health_beauty|客单价|148.10 BRL/笔|156.07 BRL/笔|7.96 BRL/笔|
|q2|home_appliances|客单价|66.32 BRL/笔|103.93 BRL/笔|37.61 BRL/笔|
|q2|home_appliances_2|客单价|572.61 BRL/笔|538.05 BRL/笔|-34.55 BRL/笔|
|q2|home_confort|客单价|126.37 BRL/笔|149.42 BRL/笔|23.05 BRL/笔|
|q2|home_construction|客单价|117.55 BRL/笔|142.87 BRL/笔|25.32 BRL/笔|
|q2|housewares|客单价|135.46 BRL/笔|107.04 BRL/笔|-28.42 BRL/笔|
|q2|industry_commerce_and_business|客单价|361.32 BRL/笔|262.74 BRL/笔|-98.58 BRL/笔|
|q2|kitchen_dining_laundry_garden_furniture|客单价|186.85 BRL/笔|105.87 BRL/笔|-80.98 BRL/笔|
|q2|luggage_accessories|客单价|109.84 BRL/笔|106.45 BRL/笔|-3.40 BRL/笔|
|q2|market_place|客单价|46.70 BRL/笔|118.66 BRL/笔|71.96 BRL/笔|
|q2|music|客单价|283.10 BRL/笔|82.97 BRL/笔|-200.13 BRL/笔|
|q2|musical_instruments|客单价|246.00 BRL/笔|269.73 BRL/笔|23.73 BRL/笔|
|q2|office_furniture|客单价|213.31 BRL/笔|281.62 BRL/笔|68.31 BRL/笔|
|q2|party_supplies|客单价|28.75 BRL/笔|91.81 BRL/笔|63.06 BRL/笔|
|q2|perfumery|客单价|122.89 BRL/笔|122.36 BRL/笔|-0.53 BRL/笔|
|q2|pet_shop|客单价|140.17 BRL/笔|148.24 BRL/笔|8.07 BRL/笔|
|q2|signaling_and_security|客单价|199.22 BRL/笔|114.10 BRL/笔|-85.12 BRL/笔|
|q2|small_appliances|客单价|233.18 BRL/笔|268.18 BRL/笔|35.00 BRL/笔|
|q2|small_appliances_home_oven_and_coffee|客单价|335.69 BRL/笔|176.28 BRL/笔|-159.41 BRL/笔|
|q2|sports_leisure|客单价|131.75 BRL/笔|117.73 BRL/笔|-14.01 BRL/笔|
|q2|stationery|客单价|102.48 BRL/笔|97.76 BRL/笔|-4.73 BRL/笔|
|q2|telephony|客单价|131.15 BRL/笔|152.39 BRL/笔|21.24 BRL/笔|
|q2|toys|客单价|115.01 BRL/笔|112.08 BRL/笔|-2.94 BRL/笔|
|q2|unknown|客单价|104.44 BRL/笔|124.17 BRL/笔|19.73 BRL/笔|
|q2|watches_gifts|客单价|187.70 BRL/笔|180.28 BRL/笔|-7.43 BRL/笔|
|q3|AC|成交商品金额|1,469.97 BRL|446.69 BRL|-1,023.28 BRL|
|q3|AL|成交商品金额|3,856.33 BRL|2,253.28 BRL|-1,603.05 BRL|
|q3|AM|成交商品金额|2,004.91 BRL|380.70 BRL|-1,624.21 BRL|
|q3|AP|成交商品金额|1,350.84 BRL|194.00 BRL|-1,156.84 BRL|
|q3|BA|成交商品金额|41,869.01 BRL|21,113.85 BRL|-20,755.16 BRL|
|q3|CE|成交商品金额|13,487.42 BRL|9,457.04 BRL|-4,030.38 BRL|
|q3|DF|成交商品金额|22,685.44 BRL|19,881.60 BRL|-2,803.84 BRL|
|q3|ES|成交商品金额|30,001.36 BRL|16,447.04 BRL|-13,554.32 BRL|
|q3|GO|成交商品金额|20,503.30 BRL|18,028.99 BRL|-2,474.31 BRL|
|q3|MA|成交商品金额|5,895.44 BRL|4,144.30 BRL|-1,751.14 BRL|
|q3|MG|成交商品金额|92,328.16 BRL|95,308.39 BRL|2,980.23 BRL|
|q3|MS|成交商品金额|6,810.83 BRL|5,551.43 BRL|-1,259.40 BRL|
|q3|MT|成交商品金额|10,599.64 BRL|4,619.24 BRL|-5,980.40 BRL|
|q3|PA|成交商品金额|13,195.94 BRL|8,928.78 BRL|-4,267.16 BRL|
|q3|PB|成交商品金额|15,188.68 BRL|7,669.63 BRL|-7,519.05 BRL|
|q3|PE|成交商品金额|24,359.04 BRL|11,648.23 BRL|-12,710.81 BRL|
|q3|PI|成交商品金额|6,933.47 BRL|2,923.23 BRL|-4,010.24 BRL|
|q3|PR|成交商品金额|45,108.95 BRL|38,500.40 BRL|-6,608.55 BRL|
|q3|RJ|成交商品金额|97,033.40 BRL|93,770.55 BRL|-3,262.85 BRL|
|q3|RN|成交商品金额|8,415.43 BRL|5,236.37 BRL|-3,179.06 BRL|
|q3|RO|成交商品金额|4,503.80 BRL|2,789.78 BRL|-1,714.02 BRL|
|q3|RR|成交商品金额|1,514.70 BRL|0.00 BRL|-1,514.70 BRL|
|q3|RS|成交商品金额|39,333.14 BRL|42,844.47 BRL|3,511.33 BRL|
|q3|SC|成交商品金额|30,923.99 BRL|32,220.93 BRL|1,296.94 BRL|
|q3|SE|成交商品金额|4,319.35 BRL|4,558.04 BRL|238.69 BRL|
|q3|SP|成交商品金额|321,647.25 BRL|387,733.71 BRL|66,086.46 BRL|
|q3|TO|成交商品金额|2,613.67 BRL|1,925.97 BRL|-687.70 BRL|
|q3|AC|成交订单量|4 笔|3 笔|-1 笔|
|q3|AL|成交订单量|22 笔|16 笔|-6 笔|
|q3|AM|成交订单量|18 笔|4 笔|-14 笔|
|q3|AP|成交订单量|6 笔|2 笔|-4 笔|
|q3|BA|成交订单量|245 笔|159 笔|-86 笔|
|q3|CE|成交订单量|84 笔|55 笔|-29 笔|
|q3|DF|成交订单量|165 笔|143 笔|-22 笔|
|q3|ES|成交订单量|122 笔|103 笔|-19 笔|
|q3|GO|成交订单量|112 笔|117 笔|5 笔|
|q3|MA|成交订单量|39 笔|29 笔|-10 笔|
|q3|MG|成交订单量|644 笔|700 笔|56 笔|
|q3|MS|成交订单量|49 笔|35 笔|-14 笔|
|q3|MT|成交订单量|47 笔|39 笔|-8 笔|
|q3|PA|成交订单量|57 笔|43 笔|-14 笔|
|q3|PB|成交订单量|51 笔|28 笔|-23 笔|
|q3|PE|成交订单量|136 笔|83 笔|-53 笔|
|q3|PI|成交订单量|32 笔|20 笔|-12 笔|
|q3|PR|成交订单量|314 笔|327 笔|13 笔|
|q3|RJ|成交订单量|696 笔|723 笔|27 笔|
|q3|RN|成交订单量|29 笔|20 笔|-9 笔|
|q3|RO|成交订单量|16 笔|8 笔|-8 笔|
|q3|RR|成交订单量|5 笔|0 笔|-5 笔|
|q3|RS|成交订单量|308 笔|293 笔|-15 笔|
|q3|SC|成交订单量|195 笔|201 笔|6 笔|
|q3|SE|成交订单量|26 笔|23 笔|-3 笔|
|q3|SP|成交订单量|2715 笔|3164 笔|449 笔|
|q3|TO|成交订单量|22 笔|13 笔|-9 笔|
|q3|AC|客单价|367.49 BRL/笔|148.90 BRL/笔|-218.60 BRL/笔|
|q3|AL|客单价|175.29 BRL/笔|140.83 BRL/笔|-34.46 BRL/笔|
|q3|AM|客单价|111.38 BRL/笔|95.17 BRL/笔|-16.21 BRL/笔|
|q3|AP|客单价|225.14 BRL/笔|97.00 BRL/笔|-128.14 BRL/笔|
|q3|BA|客单价|170.89 BRL/笔|132.79 BRL/笔|-38.10 BRL/笔|
|q3|CE|客单价|160.56 BRL/笔|171.95 BRL/笔|11.38 BRL/笔|
|q3|DF|客单价|137.49 BRL/笔|139.03 BRL/笔|1.54 BRL/笔|
|q3|ES|客单价|245.91 BRL/笔|159.68 BRL/笔|-86.23 BRL/笔|
|q3|GO|客单价|183.07 BRL/笔|154.09 BRL/笔|-28.97 BRL/笔|
|q3|MA|客单价|151.17 BRL/笔|142.91 BRL/笔|-8.26 BRL/笔|
|q3|MG|客单价|143.37 BRL/笔|136.15 BRL/笔|-7.21 BRL/笔|
|q3|MS|客单价|139.00 BRL/笔|158.61 BRL/笔|19.62 BRL/笔|
|q3|MT|客单价|225.52 BRL/笔|118.44 BRL/笔|-107.08 BRL/笔|
|q3|PA|客单价|231.51 BRL/笔|207.65 BRL/笔|-23.86 BRL/笔|
|q3|PB|客单价|297.82 BRL/笔|273.92 BRL/笔|-23.90 BRL/笔|
|q3|PE|客单价|179.11 BRL/笔|140.34 BRL/笔|-38.77 BRL/笔|
|q3|PI|客单价|216.67 BRL/笔|146.16 BRL/笔|-70.51 BRL/笔|
|q3|PR|客单价|143.66 BRL/笔|117.74 BRL/笔|-25.92 BRL/笔|
|q3|RJ|客单价|139.42 BRL/笔|129.70 BRL/笔|-9.72 BRL/笔|
|q3|RN|客单价|290.19 BRL/笔|261.82 BRL/笔|-28.37 BRL/笔|
|q3|RO|客单价|281.49 BRL/笔|348.72 BRL/笔|67.24 BRL/笔|
|q3|RS|客单价|127.70 BRL/笔|146.23 BRL/笔|18.52 BRL/笔|
|q3|SC|客单价|158.58 BRL/笔|160.30 BRL/笔|1.72 BRL/笔|
|q3|SE|客单价|166.13 BRL/笔|198.18 BRL/笔|32.05 BRL/笔|
|q3|SP|客单价|118.47 BRL/笔|122.55 BRL/笔|4.07 BRL/笔|
|q3|TO|客单价|118.80 BRL/笔|148.15 BRL/笔|29.35 BRL/笔|

## 金额变化的主要构成

category 分解 [q2]，总差额 -29,376.82 BRL：
- watches_gifts：差额 -25,397.73 BRL，变化贡献率 86.46%。
- garden_tools：差额 -9,325.18 BRL，变化贡献率 31.74%。
- fixed_telephony：差额 -6,595.22 BRL，变化贡献率 22.45%。
- office_furniture：差额 -6,466.41 BRL，变化贡献率 22.01%。
- cool_stuff：差额 -5,357.12 BRL，变化贡献率 18.24%。
state 分解 [q3]，总差额 -29,376.82 BRL：
- BA：差额 -20,755.16 BRL，变化贡献率 70.65%。
- ES：差额 -13,554.32 BRL，变化贡献率 46.14%。
- PE：差额 -12,710.81 BRL，变化贡献率 43.27%。
- PB：差额 -7,519.05 BRL，变化贡献率 25.60%。
- PR：差额 -6,608.55 BRL，变化贡献率 22.50%。

## 查询证据 q1 · verified

```sql
SELECT '2018-07' AS period, '全部' AS group_key,
  SUM(gmv_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(gmv_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_orders WHERE purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01'
UNION ALL
SELECT '2018-08' AS period, '全部' AS group_key,
  SUM(gmv_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(gmv_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_orders WHERE purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'
```

|period|group_key|gmv|orders|aov|
|---|---|---|---|---|
|2018-07|全部|867953.46|6159|140.9244130540672|
|2018-08|全部|838576.64|6351|132.03851991812314|

- shape_and_completeness: 通过
- metric_reference: 通过

## 查询证据 q2 · verified

```sql
SELECT '2018-07' AS period, category AS group_key,
  SUM(price_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(price_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_items WHERE purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01'
GROUP BY category
UNION ALL
SELECT '2018-08' AS period, category AS group_key,
  SUM(price_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(price_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_items WHERE purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'
GROUP BY category
```

|period|group_key|gmv|orders|aov|
|---|---|---|---|---|
|2018-07|agro_industry_and_commerce|6669.82|26|256.53153846153845|
|2018-07|air_conditioning|2657.86|15|177.1906666666667|
|2018-07|art|1843.2|21|87.77142857142857|
|2018-07|arts_and_craftmanship|654.57|10|65.45700000000001|
|2018-07|audio|2062.64|21|98.22095238095237|
|2018-07|auto|43466.79|324|134.15675925925927|
|2018-07|baby|21834.12|206|105.99087378640776|
|2018-07|bed_bath_table|54405.23|511|106.46816046966732|
|2018-07|books_general_interest|4077.45|25|163.09799999999998|
|2018-07|books_imported|357.79|5|71.558|
|2018-07|books_technical|1994.93|26|76.72807692307693|
|2018-07|christmas_supplies|509.56|8|63.695|
|2018-07|cine_photo|1178.54|7|168.36285714285714|
|2018-07|computers|11239.0|8|1404.875|
|2018-07|computers_accessories|41063.31|381|107.77771653543306|
|2018-07|consoles_games|8519.11|49|173.85938775510206|
|2018-07|construction_tools_construction|15237.47|98|155.48438775510203|
|2018-07|construction_tools_lights|7249.61|40|181.24025|
|2018-07|construction_tools_safety|1888.95|15|125.93|
|2018-07|cool_stuff|21152.01|113|187.1859292035398|
|2018-07|costruction_tools_garden|1922.66|19|101.19263157894737|
|2018-07|costruction_tools_tools|5501.2|10|550.12|
|2018-07|diapers_and_hygiene|121.0|3|40.333333333333336|
|2018-07|drinks|1260.17|16|78.760625|
|2018-07|dvds_blu_ray|83.99|1|83.99|
|2018-07|electronics|9270.95|142|65.28838028169015|
|2018-07|fashion_bags_accessories|6071.07|74|82.04148648648648|
|2018-07|fashion_male_clothing|208.7|5|41.739999999999995|
|2018-07|fashion_shoes|820.19|5|164.038|
|2018-07|fashion_underwear_beach|109.8|2|54.9|
|2018-07|fixed_telephony|9319.39|8|1164.92375|
|2018-07|flowers|47.99|2|23.995|
|2018-07|food|3378.17|59|57.257118644067795|
|2018-07|food_drink|778.73|14|55.62357142857143|
|2018-07|furniture_bedroom|1386.9|7|198.12857142857143|
|2018-07|furniture_decor|45393.59|343|132.34282798833817|
|2018-07|furniture_living_room|6706.64|49|136.87020408163266|
|2018-07|furniture_mattress_and_upholstery|129.9|1|129.9|
|2018-07|garden_tools|25639.88|152|168.6834210526316|
|2018-07|health_beauty|103524.22|699|148.1033190271817|
|2018-07|home_appliances|5173.03|78|66.32089743589744|
|2018-07|home_appliances_2|12597.32|22|572.6054545454546|
|2018-07|home_comfort_2|38.7|2|19.35|
|2018-07|home_confort|2906.48|23|126.36869565217391|
|2018-07|home_construction|6700.25|57|117.54824561403508|
|2018-07|housewares|62583.3|462|135.4616883116883|
|2018-07|industry_commerce_and_business|4697.21|13|361.32384615384615|
|2018-07|kitchen_dining_laundry_garden_furniture|3736.95|20|186.8475|
|2018-07|luggage_accessories|5821.72|53|109.84377358490566|
|2018-07|market_place|186.78|4|46.695|
|2018-07|music|849.3|3|283.09999999999997|
|2018-07|musical_instruments|7871.93|32|245.9978125|
|2018-07|office_furniture|13225.28|62|213.31096774193549|
|2018-07|party_supplies|57.5|2|28.75|
|2018-07|perfumery|20645.97|168|122.89267857142858|
|2018-07|pet_shop|19343.85|138|140.17282608695652|
|2018-07|signaling_and_security|3785.19|19|199.22052631578947|
|2018-07|small_appliances|8161.35|35|233.18142857142857|
|2018-07|small_appliances_home_oven_and_coffee|4699.67|14|335.6907142857143|
|2018-07|sports_leisure|54015.89|410|131.7460731707317|
|2018-07|stationery|17217.19|168|102.48327380952381|
|2018-07|telephony|26492.68|202|131.1518811881188|
|2018-07|toys|17022.0|148|115.01351351351352|
|2018-07|unknown|5222.03|50|104.44059999999999|
|2018-07|watches_gifts|95164.79|507|187.7017554240631|
|2018-08|agro_industry_and_commerce|5021.09|14|358.6492857142857|
|2018-08|air_conditioning|3556.9|17|209.2294117647059|
|2018-08|art|1481.39|18|82.29944444444445|
|2018-08|arts_and_craftmanship|901.76|9|100.19555555555556|
|2018-08|audio|2069.4|24|86.22500000000001|
|2018-08|auto|45032.58|345|130.52921739130434|
|2018-08|baby|21266.57|201|105.80383084577115|
|2018-08|bed_bath_table|60891.09|555|109.71367567567567|
|2018-08|books_general_interest|1564.78|34|46.02294117647059|
|2018-08|books_imported|749.0|1|749.0|
|2018-08|books_technical|1483.79|28|52.9925|
|2018-08|christmas_supplies|529.37|10|52.937|
|2018-08|cine_photo|595.29|8|74.41125|
|2018-08|computers|8711.5|10|871.15|
|2018-08|computers_accessories|40052.64|380|105.40168421052631|
|2018-08|consoles_games|4381.31|53|82.66622641509434|
|2018-08|construction_tools_construction|22917.16|124|184.8158064516129|
|2018-08|construction_tools_lights|8212.53|56|146.65232142857144|
|2018-08|construction_tools_safety|3970.22|21|189.05809523809523|
|2018-08|cool_stuff|15794.89|116|136.1628448275862|
|2018-08|costruction_tools_garden|3688.76|19|194.14526315789476|
|2018-08|costruction_tools_tools|1255.77|14|89.69785714285715|
|2018-08|diapers_and_hygiene|231.89|3|77.29666666666667|
|2018-08|drinks|1423.26|24|59.3025|
|2018-08|dvds_blu_ray|8.9|1|8.9|
|2018-08|electronics|10739.57|114|94.20675438596491|
|2018-08|fashio_female_clothing|129.97|2|64.985|
|2018-08|fashion_bags_accessories|8127.53|121|67.1696694214876|
|2018-08|fashion_male_clothing|381.69|3|127.23|
|2018-08|fashion_shoes|471.3|3|157.1|
|2018-08|fashion_sport|69.9|1|69.9|
|2018-08|fashion_underwear_beach|160.0|1|160.0|
|2018-08|fixed_telephony|2724.17|10|272.41700000000003|
|2018-08|food|8174.18|102|80.13901960784314|
|2018-08|food_drink|1028.61|16|64.288125|
|2018-08|furniture_bedroom|2197.0|10|219.7|
|2018-08|furniture_decor|41168.55|341|120.72888563049854|
|2018-08|furniture_living_room|5223.34|38|137.45631578947368|
|2018-08|garden_tools|16314.7|120|135.95583333333335|
|2018-08|health_beauty|119391.01|765|156.06667973856207|
|2018-08|home_appliances|6443.85|62|103.93306451612904|
|2018-08|home_appliances_2|7532.76|14|538.0542857142857|
|2018-08|home_confort|2241.28|15|149.41866666666667|
|2018-08|home_construction|6286.16|44|142.86727272727273|
|2018-08|housewares|58763.36|549|107.03708561020036|
|2018-08|industry_commerce_and_business|2364.69|9|262.74333333333334|
|2018-08|kitchen_dining_laundry_garden_furniture|2011.47|19|105.86684210526316|
|2018-08|luggage_accessories|6599.75|62|106.4475806451613|
|2018-08|market_place|949.27|8|118.65875|
|2018-08|music|497.81|6|82.96833333333333|
|2018-08|musical_instruments|10519.34|39|269.7266666666667|
|2018-08|office_furniture|6758.87|24|281.6195833333333|
|2018-08|party_supplies|1285.29|14|91.80642857142857|
|2018-08|perfumery|24839.74|203|122.3632512315271|
|2018-08|pet_shop|24608.07|166|148.24138554216867|
|2018-08|signaling_and_security|1825.59|16|114.099375|
|2018-08|small_appliances|6168.06|23|268.17652173913046|
|2018-08|small_appliances_home_oven_and_coffee|2996.72|17|176.2776470588235|
|2018-08|sports_leisure|50860.18|432|117.73189814814815|
|2018-08|stationery|15445.65|158|97.75727848101266|
|2018-08|telephony|36572.91|240|152.38712500000003|
|2018-08|toys|16923.75|151|112.07781456953643|
|2018-08|unknown|4221.65|34|124.16617647058823|
|2018-08|watches_gifts|69767.06|387|180.27664082687338|

- shape_and_completeness: 通过
- metric_reference: 通过
- additive_gmv_reconciliation: 通过

## 查询证据 q3 · verified

```sql
SELECT '2018-07' AS period, state AS group_key,
  SUM(gmv_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(gmv_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_orders WHERE purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01'
GROUP BY state
UNION ALL
SELECT '2018-08' AS period, state AS group_key,
  SUM(gmv_cents)/100.0 AS gmv,
  COUNT(DISTINCT order_id) AS orders,
  (SUM(gmv_cents)/100.0) / NULLIF(COUNT(DISTINCT order_id),0) AS aov
FROM v_orders WHERE purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'
GROUP BY state
```

|period|group_key|gmv|orders|aov|
|---|---|---|---|---|
|2018-07|AC|1469.97|4|367.4925|
|2018-07|AL|3856.33|22|175.28772727272727|
|2018-07|AM|2004.91|18|111.38388888888889|
|2018-07|AP|1350.84|6|225.14|
|2018-07|BA|41869.01|245|170.89391836734694|
|2018-07|CE|13487.42|84|160.56452380952382|
|2018-07|DF|22685.44|165|137.48751515151514|
|2018-07|ES|30001.36|122|245.9127868852459|
|2018-07|GO|20503.3|112|183.06517857142856|
|2018-07|MA|5895.44|39|151.16512820512818|
|2018-07|MG|92328.16|644|143.36670807453416|
|2018-07|MS|6810.83|49|138.9965306122449|
|2018-07|MT|10599.64|47|225.52425531914892|
|2018-07|PA|13195.94|57|231.50771929824563|
|2018-07|PB|15188.68|51|297.8172549019608|
|2018-07|PE|24359.04|136|179.11058823529413|
|2018-07|PI|6933.47|32|216.6709375|
|2018-07|PR|45108.95|314|143.65907643312102|
|2018-07|RJ|97033.4|696|139.41580459770114|
|2018-07|RN|8415.43|29|290.18724137931036|
|2018-07|RO|4503.8|16|281.4875|
|2018-07|RR|1514.7|5|302.94|
|2018-07|RS|39333.14|308|127.705|
|2018-07|SC|30923.99|195|158.58456410256412|
|2018-07|SE|4319.35|26|166.12884615384615|
|2018-07|SP|321647.25|2715|118.47044198895027|
|2018-07|TO|2613.67|22|118.80318181818183|
|2018-08|AC|446.69|3|148.89666666666668|
|2018-08|AL|2253.28|16|140.83|
|2018-08|AM|380.7|4|95.175|
|2018-08|AP|194.0|2|97.0|
|2018-08|BA|21113.85|159|132.79150943396226|
|2018-08|CE|9457.04|55|171.94618181818183|
|2018-08|DF|19881.6|143|139.03216783216783|
|2018-08|ES|16447.04|103|159.68|
|2018-08|GO|18028.99|117|154.09393162393164|
|2018-08|MA|4144.3|29|142.90689655172415|
|2018-08|MG|95308.39|700|136.15484285714285|
|2018-08|MS|5551.43|35|158.61228571428572|
|2018-08|MT|4619.24|39|118.44205128205128|
|2018-08|PA|8928.78|43|207.64604651162793|
|2018-08|PB|7669.63|28|273.91535714285715|
|2018-08|PE|11648.23|83|140.3401204819277|
|2018-08|PI|2923.23|20|146.1615|
|2018-08|PR|38500.4|327|117.73822629969419|
|2018-08|RJ|93770.55|723|129.69647302904565|
|2018-08|RN|5236.37|20|261.8185|
|2018-08|RO|2789.78|8|348.7225|
|2018-08|RS|42844.47|293|146.22686006825938|
|2018-08|SC|32220.93|201|160.3031343283582|
|2018-08|SE|4558.04|23|198.17565217391305|
|2018-08|SP|387733.71|3164|122.54542035398231|
|2018-08|TO|1925.97|13|148.15153846153845|

- shape_and_completeness: 通过
- metric_reference: 通过
- additive_gmv_reconciliation: 通过

## 限制与未完成部分

- 解释可观察的构成变化，不证明营销、竞争等因果关系。
- 已交付订单口径基于数据快照；原始数据末月可能不完整。
- 指标核验只检查声明的查询规格，不能保证模型正确理解了用户意图。
- 品类订单数可重叠；客单价与延迟率不能按分组直接相加。
- 金额变化贡献率可能为负或超过百分之百，表示其他分组存在抵消；总变化为零时不计算贡献率。
- 〔数字请见证据表〕 月数据不完整：快照最大下单日为 〔数字请见证据表〕-〔数字请见证据表〕-〔数字请见证据表〕，〔数字请见证据表〕 月金额与订单量偏低，环比变化不能代表完整月份趋势。
- 仅覆盖已交付订单快照，不代表当月实时确认收入；退货退款、营销与利润数据不可用。
- 品类订单数存在跨品类重叠，不可相加；品类金额可相加。
- 品类维度金额来自 v_items 商品明细汇总，订单与客单价来自 v_orders，两者口径不同不可直接连接求和。
- 本次未计算延迟交付率（late_rate），计划未要求该指标。