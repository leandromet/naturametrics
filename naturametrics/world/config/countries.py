"""Country names in Portuguese and English for the boundary set ``USDOS/LSIB/2017``.

The key is the set's own spelling (``COUNTRY_NA``). One value: the English name is the key itself.
Two values: (Portuguese, English). Territories, islands of another state and disputed areas are
left out on purpose: a picture that names one side of a dispute would take that side.
"""

from __future__ import annotations

NAMES: dict[str, str | tuple[str, str]] = {
    "Afghanistan": "Afeganistão", "Albania": "Albânia", "Algeria": "Argélia", "Andorra": "Andorra",
    "Angola": "Angola", "Antigua & Barbuda": ("Antígua e Barbuda", "Antigua and Barbuda"),
    "Argentina": "Argentina", "Armenia": "Armênia", "Australia": "Austrália", "Austria": "Áustria",
    "Azerbaijan": "Azerbaijão", "Bahamas, The": ("Bahamas", "The Bahamas"), "Bahrain": "Bahrein",
    "Bangladesh": "Bangladesh", "Barbados": "Barbados", "Belarus": "Belarus", "Belgium": "Bélgica",
    "Belize": "Belize", "Benin": "Benin", "Bhutan": "Butão", "Bolivia": "Bolívia",
    "Bosnia & Herzegovina": ("Bósnia e Herzegovina", "Bosnia and Herzegovina"), "Botswana": "Botsuana",
    "Brazil": "Brasil", "Brunei": "Brunei", "Bulgaria": "Bulgária", "Burkina Faso": "Burkina Faso",
    "Burma": ("Mianmar", "Myanmar"), "Burundi": "Burundi", "Cabo Verde": "Cabo Verde",
    "Cambodia": "Camboja", "Cameroon": "Camarões", "Canada": "Canadá",
    "Central African Rep": ("República Centro-Africana", "Central African Republic"), "Chad": "Chade",
    "Chile": "Chile", "China": "China", "Colombia": "Colômbia", "Comoros": "Comores",
    "Congo, Dem Rep of the": ("República Democrática do Congo", "Democratic Republic of the Congo"),
    "Congo, Rep of the": ("República do Congo", "Republic of the Congo"), "Costa Rica": "Costa Rica",
    "Cote d'Ivoire": ("Costa do Marfim", "Côte d'Ivoire"), "Croatia": "Croácia", "Cuba": "Cuba",
    "Cyprus": "Chipre", "Czechia": "Tchéquia", "Denmark": "Dinamarca", "Djibouti": "Djibuti",
    "Dominica": "Dominica", "Dominican Republic": "República Dominicana", "Ecuador": "Equador",
    "Egypt": "Egito", "El Salvador": "El Salvador", "Equatorial Guinea": "Guiné Equatorial",
    "Eritrea": "Eritreia", "Estonia": "Estônia", "Ethiopia": "Etiópia", "Fiji": "Fiji",
    "Finland": "Finlândia", "France": "França", "Gabon": "Gabão", "Gambia, The": ("Gâmbia", "The Gambia"),
    "Georgia": "Geórgia", "Germany": "Alemanha", "Ghana": "Gana", "Greece": "Grécia",
    "Grenada": "Granada", "Guatemala": "Guatemala", "Guinea": "Guiné", "Guinea-Bissau": "Guiné-Bissau",
    "Guyana": "Guiana", "Haiti": "Haiti", "Honduras": "Honduras", "Hungary": "Hungria",
    "Iceland": "Islândia", "India": "Índia", "Indonesia": "Indonésia", "Iran": "Irã", "Iraq": "Iraque",
    "Ireland": "Irlanda", "Israel": "Israel", "Italy": "Itália", "Jamaica": "Jamaica", "Japan": "Japão",
    "Jordan": "Jordânia", "Kazakhstan": "Cazaquistão", "Kenya": "Quênia", "Kiribati": "Kiribati",
    "Korea, North": ("Coreia do Norte", "North Korea"), "Korea, South": ("Coreia do Sul", "South Korea"),
    "Kosovo": "Kosovo", "Kuwait": "Kuwait", "Kyrgyzstan": "Quirguistão", "Laos": "Laos",
    "Latvia": "Letônia", "Lebanon": "Líbano", "Lesotho": "Lesoto", "Liberia": "Libéria", "Libya": "Líbia",
    "Liechtenstein": "Liechtenstein", "Lithuania": "Lituânia", "Luxembourg": "Luxemburgo",
    "Macedonia": ("Macedônia do Norte", "North Macedonia"), "Madagascar": "Madagascar",
    "Malawi": "Malaui", "Malaysia": "Malásia", "Maldives": "Maldivas", "Mali": "Mali", "Malta": "Malta",
    "Marshall Is": ("Ilhas Marshall", "Marshall Islands"), "Mauritania": "Mauritânia",
    "Mauritius": "Maurício", "Mexico": "México", "Micronesia, Fed States of": ("Micronésia", "Micronesia"),
    "Moldova": "Moldávia", "Monaco": "Mônaco", "Mongolia": "Mongólia", "Montenegro": "Montenegro",
    "Morocco": "Marrocos", "Mozambique": "Moçambique", "Namibia": "Namíbia", "Nauru": "Nauru",
    "Nepal": "Nepal", "Netherlands": "Países Baixos", "New Zealand": "Nova Zelândia",
    "Nicaragua": "Nicarágua", "Niger": "Níger", "Nigeria": "Nigéria", "Norway": "Noruega", "Oman": "Omã",
    "Pakistan": "Paquistão", "Palau": "Palau", "Panama": "Panamá", "Papua New Guinea": "Papua-Nova Guiné",
    "Paraguay": "Paraguai", "Peru": "Peru", "Philippines": "Filipinas", "Poland": "Polônia",
    "Portugal": "Portugal", "Portugal [Azores]": ("Portugal", "Portugal"),
    "Portugal [Madeira Is]": ("Portugal", "Portugal"), "Qatar": "Catar", "Romania": "Romênia",
    "Russia": "Rússia", "Rwanda": "Ruanda", "Samoa": "Samoa", "San Marino": "San Marino",
    "Sao Tome & Principe": ("São Tomé e Príncipe", "São Tomé and Príncipe"),
    "Saudi Arabia": "Arábia Saudita", "Senegal": "Senegal", "Serbia": "Sérvia", "Seychelles": "Seicheles",
    "Sierra Leone": "Serra Leoa", "Singapore": "Singapura", "Slovakia": "Eslováquia",
    "Slovenia": "Eslovênia", "Solomon Is": ("Ilhas Salomão", "Solomon Islands"), "Somalia": "Somália",
    "South Africa": "África do Sul", "South Sudan": "Sudão do Sul", "Spain": "Espanha",
    "Spain [Canary Is]": ("Espanha", "Spain"), "Sri Lanka": "Sri Lanka",
    "St Kitts & Nevis": ("São Cristóvão e Névis", "Saint Kitts and Nevis"),
    "St Lucia": ("Santa Lúcia", "Saint Lucia"),
    "St Vincent & the Grenadines": ("São Vicente e Granadinas", "Saint Vincent and the Grenadines"),
    "Sudan": "Sudão", "Suriname": "Suriname", "Swaziland": ("Essuatíni", "Eswatini"), "Sweden": "Suécia",
    "Switzerland": "Suíça", "Syria": "Síria", "Tajikistan": "Tajiquistão", "Tanzania": "Tanzânia",
    "Thailand": "Tailândia", "Timor-Leste": "Timor-Leste", "Togo": "Togo", "Tonga": "Tonga",
    "Trinidad & Tobago": ("Trinidad e Tobago", "Trinidad and Tobago"), "Tunisia": "Tunísia",
    "Turkey": ("Turquia", "Türkiye"), "Turkmenistan": "Turcomenistão", "Tuvalu": "Tuvalu",
    "Uganda": "Uganda", "Ukraine": "Ucrânia", "United Arab Emirates": "Emirados Árabes Unidos",
    "United Kingdom": "Reino Unido", "United States": "Estados Unidos", "Uruguay": "Uruguai",
    "Uzbekistan": "Uzbequistão", "Vanuatu": "Vanuatu", "Vatican City": "Vaticano",
    "Venezuela": "Venezuela", "Vietnam": "Vietnã", "Yemen": "Iêmen", "Zambia": "Zâmbia",
    "Zimbabwe": "Zimbábue",
}


def name_of(key: str, lang: str) -> str:
    """The country's name in ``lang``, or "" when the boundary set names no single country here."""
    entry = NAMES.get(key)
    if entry is None:
        return ""
    pt, en = entry if isinstance(entry, tuple) else (entry, key)
    return pt if lang == "pt" else en
