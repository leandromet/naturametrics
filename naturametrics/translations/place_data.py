"""Words of the "more about this place" themes (``services/place_view.py``), for the four pages.

Every theme has: title, what it answers, source with licence, limits, message for no data, and the
opening of its button. No cause is claimed; the causes of tree loss are said to be a model's estimate.
"""

PLACE_PT = {
    "place_title": "Mais sobre este lugar",
    "place_hint": "Cada tema é calculado quando você pede, para o raio escolhido acima.",
    "place_run": "Calcular",
    "place_running": "Calculando…",
    "place_failed": "Não foi possível calcular agora. Tente de novo.",
    "place_too_small": "As células deste dado são grandes. Escolha um raio de {r} km ou mais.",
    "place_source": "Fonte: {source} Anos: {years}. Célula: {cell}.",
    "place_h_year": "Ano",
    "place_caption": "{title}, ano a ano.",
    "place_sheet_note": "Tema", "place_sheet_source": "Fonte e licença", "place_sheet_limits": "Limites",
    "place_sheet_asset": "Conjunto no Earth Engine", "place_sheet_scale": "Escala do cálculo (m)",
    "place_sheet_radius": "Raio (km)", "place_sheet_square": "Quadrado", "yes_word": "sim", "no_word": "não",

    "city_title": "Cidade e pessoas",
    "city_desc": "Quanto de construção há no chão e quantas pessoas moram aqui, a cada 5 anos.",
    "city_source": "GHSL P2023A, Centro Comum de Pesquisa da Comissão Europeia (uso livre com citação).",
    "city_cell": "100 m",
    "city_limits": "Os anos entre as imagens de satélite são preenchidos por cálculo. As pessoas são uma estimativa: "
                   "o censo é repartido pelas áreas construídas. Um desastre ou uma obra recente pode não aparecer.",
    "city_empty": "Nenhuma construção nem morador registrados nesta área.",
    "city_say": "As construções ocupavam {a} em {y0} e {b} em {y1}.",
    "city_say_people": " A estimativa de moradores foi de {pa} para {pb}.",
    "city_people_hidden": "O número de pessoas não é mostrado no Canadá.",
    "city_built": "Construções (ha)", "city_pct": "Parte da área (%)", "city_people": "Moradores",

    "heat_title": "Calor do chão",
    "heat_desc": "A temperatura do chão, de dia e de noite, aqui dentro e no anel em volta.",
    "heat_source": "MODIS MYD11A2 v6.1, NASA LP DAAC (uso livre).",
    "heat_cell": "cerca de 1 km",
    "heat_limits": "É a temperatura da superfície, não a do ar. O satélite só vê o chão sem nuvens: as semanas nubladas "
                   "ficam de fora. O anel vai até o dobro do raio; rio, lago ou montanha nele muda a comparação. "
                   "Desde 2022 o satélite passa um pouco mais tarde a cada ano: compare dentro e fora, não um ano "
                   "recente com um antigo.",
    "heat_empty": "Faltam semanas sem nuvens para calcular a temperatura aqui.",
    "heat_say": "Em {y1}, comparado com o anel em volta, o chão aqui estava {day} de dia e {night} de noite.",
    "heat_say_day": "Em {y1}, comparado com o anel em volta, o chão aqui estava {day} de dia.",
    "heat_say_night": "Em {y1}, comparado com o anel em volta, o chão aqui estava {night} de noite.",
    "heat_warmer": "{d} °C mais quente", "heat_cooler": "{d} °C mais frio", "heat_same": "igual",
    "heat_day": "Dia, aqui (°C)", "heat_day_ring": "Dia, anel (°C)", "heat_day_diff": "Diferença de dia (°C)",
    "heat_night": "Noite, aqui (°C)", "heat_night_ring": "Noite, anel (°C)",
    "heat_night_diff": "Diferença de noite (°C)",
    "heat_chart_day": "Diferença de dia", "heat_chart_night": "Diferença de noite",
    "heat_drift": "horário do satélite muda →",
    "heat_axis": "Aqui menos o anel (°C)",

    "water_title": "Água ano a ano",
    "water_desc": "Quanto da área estava coberto por água: rios, lagos, represas.",
    "water_source": "Global Surface Water 1.4, EC JRC/Google (uso livre com citação).",
    "water_br_source": "MapBiomas Água, Coleção 5 (CC BY-SA 4.0).",
    "water_cell": "30 m",
    "water_limits": "Rios estreitos, água sob árvores e cheias curtas podem faltar. A série termina em 2021. "
                    "Anos em que o satélite não viu mais de 5% da área ficam de fora.",
    "water_br_limits": "Rios estreitos, água sob árvores e cheias curtas podem faltar.",
    "water_empty": "Nenhuma água mapeada nesta área.",
    "water_say": "A água cobria {a} em {y0} e {b} em {y1}.",
    "water_say_peak": " O ano com mais água foi {yh} ({h}) e o com menos, {yl} ({l}).",
    "water_skipped": " Sem dados suficientes em {n} anos.",
    "water_total": "Água (ha)", "water_all": "Água o ano todo (ha)", "water_part": "Água em parte do ano (ha)",

    "lights_title": "Luzes da noite",
    "lights_desc": "O brilho das luzes visto do espaço, a mediana dos meses de cada ano.",
    "lights_source": "VIIRS DNB mensal, Earth Observation Group, Colorado School of Mines (domínio público).",
    "lights_cell": "cerca de 460 m",
    "lights_limits": "A troca de lâmpadas por LED muda o resultado: o satélite vê pouco a luz azul do LED, e o brilho "
                     "pode cair sem a cidade apagar. Fogo, neve e luar também mexem no valor. O valor é a média da "
                     "área, em nanowatts por cm² por esterradiano.",
    "lights_empty": "Sem medidas de luz para esta área.",
    "lights_say": "O brilho médio era {a} em {y0} e {b} em {y1}.",
    "lights_col": "Brilho médio (nW/cm²/sr)",

    "drivers_title": "Causas prováveis da perda de árvores",
    "drivers_desc": "Um modelo diz qual a causa principal em cada quadrado de 1 km. A perda vem do mapa Hansen.",
    "drivers_source": "Causas: WRI e Google DeepMind, v1.3 (CC BY 4.0). Perda: Hansen/UMD/Google/USGS/NASA v1.13 "
                      "(CC BY 4.0).",
    "drivers_cell": "1 km para a causa, 30 m para a perda",
    "drivers_limits": "É a estimativa de um modelo, não uma prova. Cada quadrado de 1 km recebe uma só causa, a "
                      "principal em todo o período. Não serve para dizer quem fez ou se foi legal. Perda de árvores "
                      "inclui plantios cortados.",
    "drivers_empty": "O mapa Hansen não mostra perda de árvores nesta área entre 2001 e 2025.",
    "drivers_say": "O mapa Hansen mostra {t} de perda de árvores entre 2001 e 2025. Para o modelo, a causa principal "
                   "em {p} dessa perda é: {c}.",
    "drivers_say_unknown": "O mapa Hansen mostra {t} de perda de árvores entre 2001 e 2025. O modelo não dá uma causa.",
    "drivers_cause": "Causa, segundo o modelo", "drivers_ha": "Perda (ha)", "drivers_pct": "Parte da perda (%)",
    "drivers_caption": "Perda de árvores de 2001 a 2025, por causa provável.",
    "cause_farm": "agropecuária permanente", "cause_commodity": "mineração e energia",
    "cause_shifting": "roça com pousio", "cause_logging": "corte de madeira", "cause_wildfire": "incêndio",
    "cause_settlement": "cidades e estradas", "cause_natural": "outras causas naturais",
    "cause_unknown": "sem causa no modelo",
}

PLACE_EN = {
    "place_title": "More about this place",
    "place_hint": "Each theme is worked out when you ask for it, for the radius chosen above.",
    "place_run": "Work it out",
    "place_running": "Working…",
    "place_failed": "This could not be worked out now. Try again.",
    "place_too_small": "The cells of this data are large. Choose a radius of {r} km or more.",
    "place_source": "Source: {source} Years: {years}. Cell: {cell}.",
    "place_h_year": "Year",
    "place_caption": "{title}, year by year.",
    "place_sheet_note": "Theme", "place_sheet_source": "Source and licence", "place_sheet_limits": "Limits",
    "place_sheet_asset": "Earth Engine dataset", "place_sheet_scale": "Scale of the calculation (m)",
    "place_sheet_radius": "Radius (km)", "place_sheet_square": "Square", "yes_word": "yes", "no_word": "no",

    "city_title": "City and people",
    "city_desc": "How much ground is built on and how many people live here, every 5 years.",
    "city_source": "GHSL P2023A, European Commission Joint Research Centre (free to use, with citation).",
    "city_cell": "100 m",
    "city_limits": "Years between satellite images are filled in by calculation. People are an estimate: the census is "
                   "shared out over the built areas. A disaster or a recent building may not show.",
    "city_empty": "No buildings and no residents recorded in this area.",
    "city_say": "Buildings covered {a} in {y0} and {b} in {y1}.",
    "city_say_people": " The estimate of residents went from {pa} to {pb}.",
    "city_people_hidden": "The number of people is not shown in Canada.",
    "city_built": "Buildings (ha)", "city_pct": "Share of the area (%)", "city_people": "Residents",

    "heat_title": "Ground heat",
    "heat_desc": "The temperature of the ground, by day and by night, in here and in the ring around.",
    "heat_source": "MODIS MYD11A2 v6.1, NASA LP DAAC (free to use).",
    "heat_cell": "about 1 km",
    "heat_limits": "This is the temperature of the surface, not of the air. The satellite sees the ground only without "
                   "clouds: cloudy weeks are left out. The ring goes out to twice the radius; a river, a lake or a "
                   "mountain in it changes the comparison. Since 2022 the satellite passes a little later each year: "
                   "compare inside with outside, not a recent year with an old one.",
    "heat_empty": "There are too few weeks without clouds to work out the temperature here.",
    "heat_say": "In {y1}, compared with the ring around, the ground here was {day} by day and {night} by night.",
    "heat_say_day": "In {y1}, compared with the ring around, the ground here was {day} by day.",
    "heat_say_night": "In {y1}, compared with the ring around, the ground here was {night} by night.",
    "heat_warmer": "{d} °C warmer", "heat_cooler": "{d} °C cooler", "heat_same": "the same",
    "heat_day": "Day, here (°C)", "heat_day_ring": "Day, ring (°C)", "heat_day_diff": "Day difference (°C)",
    "heat_night": "Night, here (°C)", "heat_night_ring": "Night, ring (°C)",
    "heat_night_diff": "Night difference (°C)",
    "heat_chart_day": "Day difference", "heat_chart_night": "Night difference",
    "heat_drift": "satellite time shifts →",
    "heat_axis": "Here minus the ring (°C)",

    "water_title": "Water by year",
    "water_desc": "How much of the area was under water: rivers, lakes, reservoirs.",
    "water_source": "Global Surface Water 1.4, EC JRC/Google (free to use, with citation).",
    "water_br_source": "MapBiomas Water, Collection 5 (CC BY-SA 4.0).",
    "water_cell": "30 m",
    "water_limits": "Narrow rivers, water under trees and short floods can be missing. The series ends in 2021. Years "
                    "when the satellite missed more than 5% of the area are left out.",
    "water_br_limits": "Narrow rivers, water under trees and short floods can be missing.",
    "water_empty": "No water is mapped in this area.",
    "water_say": "Water covered {a} in {y0} and {b} in {y1}.",
    "water_say_peak": " The year with most water was {yh} ({h}) and the one with least, {yl} ({l}).",
    "water_skipped": " Too little data in {n} years.",
    "water_total": "Water (ha)", "water_all": "Water all year (ha)", "water_part": "Water part of the year (ha)",

    "lights_title": "Night lights",
    "lights_desc": "How bright the lights are from space, the median of the months of each year.",
    "lights_source": "VIIRS DNB monthly, Earth Observation Group, Colorado School of Mines (public domain).",
    "lights_cell": "about 460 m",
    "lights_limits": "Changing lamps to LED affects the result: the satellite hardly sees the blue light of LED, so the "
                     "brightness can fall while the town stays lit. Fire, snow and moonlight move it too. The value is "
                     "the mean of the area, in nanowatts per cm² per steradian.",
    "lights_empty": "There are no light measurements for this area.",
    "lights_say": "The mean brightness was {a} in {y0} and {b} in {y1}.",
    "lights_col": "Mean brightness (nW/cm²/sr)",

    "drivers_title": "Likely causes of tree loss",
    "drivers_desc": "A model gives the main cause in each 1 km square. The loss comes from the Hansen map.",
    "drivers_source": "Causes: WRI and Google DeepMind, v1.3 (CC BY 4.0). Loss: Hansen/UMD/Google/USGS/NASA v1.13 "
                      "(CC BY 4.0).",
    "drivers_cell": "1 km for the cause, 30 m for the loss",
    "drivers_limits": "This is a model's estimate, not proof. Each 1 km square gets one cause only, the main one over "
                      "the whole period. It cannot say who did it or whether it was legal. Tree loss includes "
                      "plantations that were cut.",
    "drivers_empty": "The Hansen map shows no tree loss in this area between 2001 and 2025.",
    "drivers_say": "The Hansen map shows {t} of tree loss between 2001 and 2025. In the model, the main cause for {p} "
                   "of that loss is: {c}.",
    "drivers_say_unknown": "The Hansen map shows {t} of tree loss between 2001 and 2025. The model gives no cause.",
    "drivers_cause": "Cause, in the model", "drivers_ha": "Loss (ha)", "drivers_pct": "Share of the loss (%)",
    "drivers_caption": "Tree loss from 2001 to 2025, by likely cause.",
    "cause_farm": "permanent farming", "cause_commodity": "mining and energy",
    "cause_shifting": "farming with fallow", "cause_logging": "logging", "cause_wildfire": "wildfire",
    "cause_settlement": "towns and roads", "cause_natural": "other natural causes",
    "cause_unknown": "no cause in the model",
}
