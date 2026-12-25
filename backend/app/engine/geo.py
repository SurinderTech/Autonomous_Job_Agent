from __future__ import annotations

import math
import re
from typing import Any

# Full structured Country -> States/UTs -> Major Cities catalog
LOCATION_CATALOG: dict[str, dict[str, Any]] = {
    "IN": {
        "name": "India",
        "code": "IN",
        "states": {
            "Punjab": ["Mohali", "Chandigarh", "Ludhiana", "Jalandhar", "Amritsar", "Patiala", "Zirakpur", "Bathinda", "Pathankot", "Hoshiarpur", "Kharar", "Phagwara", "Moga"],
            "Chandigarh": ["Chandigarh", "Mohali", "Panchkula"],
            "Haryana": ["Gurugram", "Faridabad", "Panchkula", "Ambala", "Panipat", "Karnal", "Hisar", "Rohtak", "Sonipat"],
            "Delhi": ["New Delhi", "Delhi NCR"],
            "Karnataka": ["Bengaluru", "Mysuru", "Mangaluru", "Hubballi", "Belagavi"],
            "Maharashtra": ["Mumbai", "Pune", "Navi Mumbai", "Thane", "Nagpur", "Nashik", "Aurangabad"],
            "Telangana": ["Hyderabad", "Warangal", "Nizamabad"],
            "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem"],
            "Uttar Pradesh": ["Noida", "Greater Noida", "Lucknow", "Ghaziabad", "Kanpur", "Agra", "Varanasi", "Prayagraj"],
            "Gujarat": ["Ahmedabad", "Gandhinagar", "Surat", "Vadodara", "Rajkot"],
            "Rajasthan": ["Jaipur", "Jodhpur", "Udaipur", "Kota"],
            "Kerala": ["Kochi", "Thiruvananthapuram", "Kozhikode", "Thrissur"],
            "West Bengal": ["Kolkata", "Siliguri", "Durgapur"],
            "Madhya Pradesh": ["Indore", "Bhopal", "Jabalpur", "Gwalior"],
            "Himachal Pradesh": ["Shimla", "Baddi", "Dharamshala", "Solan", "Mandi"],
            "Uttarakhand": ["Dehradun", "Haridwar", "Roorkee"],
            "Odisha": ["Bhubaneswar", "Cuttack", "Rourkela"],
            "Bihar": ["Patna", "Gaya", "Muzaffarpur"],
            "Jharkhand": ["Ranchi", "Jamshedpur", "Dhanbad"],
            "Assam": ["Guwahati", "Dibrugarh", "Silchar"],
            "Goa": ["Panaji", "Margao", "Verna"],
            "Andhra Pradesh": ["Visakhapatnam", "Vijayawada", "Tirupati", "Amaravati"],
            "Chhattisgarh": ["Raipur", "Bhilai", "Bilaspur"],
            "Jammu and Kashmir": ["Jammu", "Srinagar"],
            "Puducherry": ["Puducherry"],
            "Tripura": ["Agartala"],
            "Meghalaya": ["Shillong"],
            "Manipur": ["Imphal"],
            "Nagaland": ["Kohima", "Dimapur"],
            "Mizoram": ["Aizawl"],
            "Arunachal Pradesh": ["Itanagar"],
            "Sikkim": ["Gangtok"],
            "Ladakh": ["Leh"],
            "Andaman and Nicobar Islands": ["Port Blair"],
            "Dadra and Nagar Haveli and Daman and Diu": ["Daman", "Silvassa"],
            "Lakshadweep": ["Kavaratti"],
        },
    },
    "US": {
        "name": "United States",
        "code": "US",
        "states": {
            "California": ["San Francisco", "San Jose", "Palo Alto", "Mountain View", "Los Angeles", "San Diego"],
            "New York": ["New York City", "Brooklyn", "Buffalo"],
            "Texas": ["Austin", "Dallas", "Houston", "San Antonio"],
            "Washington": ["Seattle", "Bellevue", "Redmond"],
            "Massachusetts": ["Boston", "Cambridge"],
            "Illinois": ["Chicago"],
            "Georgia": ["Atlanta"],
            "Florida": ["Miami", "Tampa", "Orlando"],
            "Colorado": ["Denver", "Boulder"],
            "North Carolina": ["Raleigh", "Charlotte"],
            "Virginia": ["Arlington", "Reston", "Stafford"],
            "Pennsylvania": ["Philadelphia", "Pittsburgh"],
        },
    },
    "GB": {
        "name": "United Kingdom",
        "code": "GB",
        "states": {
            "England": ["London", "Manchester", "Birmingham", "Bristol", "Cambridge", "Oxford", "Leeds"],
            "Scotland": ["Edinburgh", "Glasgow"],
            "Wales": ["Cardiff"],
        },
    },
    "CA": {
        "name": "Canada",
        "code": "CA",
        "states": {
            "Ontario": ["Toronto", "Ottawa", "Waterloo"],
            "British Columbia": ["Vancouver", "Victoria"],
            "Quebec": ["Montreal"],
            "Alberta": ["Calgary", "Edmonton"],
        },
    },
    "DE": {
        "name": "Germany",
        "code": "DE",
        "states": {
            "Berlin": ["Berlin"],
            "Bavaria": ["Munich"],
            "Hamburg": ["Hamburg"],
            "Hesse": ["Frankfurt"],
            "North Rhine-Westphalia": ["Cologne", "Dusseldorf"],
            "Baden-Wurttemberg": ["Stuttgart"],
        },
    },
    "AE": {
        "name": "United Arab Emirates",
        "code": "AE",
        "states": {
            "Dubai": ["Dubai"],
            "Abu Dhabi": ["Abu Dhabi"],
            "Sharjah": ["Sharjah"],
        },
    },
    "SG": {
        "name": "Singapore",
        "code": "SG",
        "states": {
            "Singapore": ["Singapore"],
        },
    },
    "AU": {
        "name": "Australia",
        "code": "AU",
        "states": {
            "New South Wales": ["Sydney"],
            "Victoria": ["Melbourne"],
            "Queensland": ["Brisbane"],
            "Western Australia": ["Perth"],
        },
    },
}

# Tuple format: (display_label, country_code, state_name, lat, lon, aliases)
CITY_HUBS: list[tuple[str, str, str, float, float, tuple[str, ...]]] = [
    # India - Punjab & Chandigarh Tricity
    ("Mohali, Punjab", "IN", "Punjab", 30.7046, 76.7179, ("mohali", "sahibzada ajit singh nagar", "sas nagar")),
    ("Chandigarh", "IN", "Chandigarh", 30.7333, 76.7794, ("chandigarh", "chd")),
    ("Zirakpur, Punjab", "IN", "Punjab", 30.6425, 76.8173, ("zirakpur",)),
    ("Panchkula, Haryana", "IN", "Haryana", 30.6942, 76.8606, ("panchkula",)),
    ("Kharar, Punjab", "IN", "Punjab", 30.7463, 76.6469, ("kharar",)),
    ("Dera Bassi, Punjab", "IN", "Punjab", 30.5973, 76.8439, ("dera bassi", "derabassi")),
    ("Rajpura, Punjab", "IN", "Punjab", 30.4840, 76.5940, ("rajpura",)),
    ("Patiala, Punjab", "IN", "Punjab", 30.3398, 76.3869, ("patiala",)),
    ("Ludhiana, Punjab", "IN", "Punjab", 30.9010, 75.8573, ("ludhiana",)),
    ("Jalandhar, Punjab", "IN", "Punjab", 31.3260, 75.5762, ("jalandhar",)),
    ("Phagwara, Punjab", "IN", "Punjab", 31.2240, 75.7708, ("phagwara",)),
    ("Amritsar, Punjab", "IN", "Punjab", 31.6340, 74.8723, ("amritsar",)),
    ("Bathinda, Punjab", "IN", "Punjab", 30.2110, 74.9455, ("bathinda",)),
    ("Pathankot, Punjab", "IN", "Punjab", 32.2643, 75.6421, ("pathankot",)),
    ("Hoshiarpur, Punjab", "IN", "Punjab", 31.5143, 75.9115, ("hoshiarpur",)),
    ("Moga, Punjab", "IN", "Punjab", 30.8165, 75.1717, ("moga",)),
    ("Batala, Punjab", "IN", "Punjab", 31.8234, 75.2031, ("batala",)),
    ("Punjab, India", "IN", "Punjab", 30.7046, 76.7179, ("punjab",)),
    # Haryana & Himachal & Delhi NCR
    ("Ambala, Haryana", "IN", "Haryana", 30.3782, 76.7767, ("ambala",)),
    ("Gurugram, Haryana", "IN", "Haryana", 28.4595, 77.0266, ("gurugram", "gurgaon")),
    ("Faridabad, Haryana", "IN", "Haryana", 28.4089, 77.3178, ("faridabad",)),
    ("Panipat, Haryana", "IN", "Haryana", 29.3909, 76.9635, ("panipat",)),
    ("Karnal, Haryana", "IN", "Haryana", 29.6857, 76.9905, ("karnal",)),
    ("Hisar, Haryana", "IN", "Haryana", 29.1492, 75.7217, ("hisar",)),
    ("Rohtak, Haryana", "IN", "Haryana", 28.8955, 76.6066, ("rohtak",)),
    ("Sonipat, Haryana", "IN", "Haryana", 28.9931, 77.0151, ("sonipat",)),
    ("Baddi, HP", "IN", "Himachal Pradesh", 30.9578, 76.7914, ("baddi",)),
    ("Shimla, HP", "IN", "Himachal Pradesh", 31.1048, 77.1734, ("shimla",)),
    ("Dharamshala, HP", "IN", "Himachal Pradesh", 32.2190, 76.3234, ("dharamshala",)),
    ("Solan, HP", "IN", "Himachal Pradesh", 30.9045, 77.0967, ("solan",)),
    ("New Delhi, Delhi", "IN", "Delhi", 28.6139, 77.2090, ("new delhi", "delhi", "delhi ncr", "ncr")),
    ("Noida, UP", "IN", "Uttar Pradesh", 28.5355, 77.3910, ("noida", "greater noida")),
    ("Ghaziabad, UP", "IN", "Uttar Pradesh", 28.6692, 77.4538, ("ghaziabad",)),
    ("Lucknow, UP", "IN", "Uttar Pradesh", 26.8467, 80.9462, ("lucknow",)),
    ("Kanpur, UP", "IN", "Uttar Pradesh", 26.4499, 80.3319, ("kanpur",)),
    ("Agra, UP", "IN", "Uttar Pradesh", 27.1767, 78.0081, ("agra",)),
    ("Varanasi, UP", "IN", "Uttar Pradesh", 25.3176, 82.9739, ("varanasi",)),
    ("Prayagraj, UP", "IN", "Uttar Pradesh", 25.4358, 81.8463, ("prayagraj", "allahabad")),
    # All Other Indian States & Major Cities
    ("Bengaluru, Karnataka", "IN", "Karnataka", 12.9716, 77.5946, ("bengaluru", "bangalore", "blr")),
    ("Mysuru, Karnataka", "IN", "Karnataka", 12.2958, 76.6394, ("mysuru", "mysore")),
    ("Mangaluru, Karnataka", "IN", "Karnataka", 12.9141, 74.8560, ("mangaluru", "mangalore")),
    ("Hubballi, Karnataka", "IN", "Karnataka", 15.3647, 75.1240, ("hubballi", "hubli")),
    ("Hyderabad, Telangana", "IN", "Telangana", 17.3850, 78.4867, ("hyderabad", "hyd", "secunderabad")),
    ("Warangal, Telangana", "IN", "Telangana", 17.9689, 79.5941, ("warangal",)),
    ("Pune, Maharashtra", "IN", "Maharashtra", 18.5204, 73.8567, ("pune", "pimpri", "chinchwad")),
    ("Mumbai, Maharashtra", "IN", "Maharashtra", 19.0760, 72.8777, ("mumbai", "bombay")),
    ("Navi Mumbai, Maharashtra", "IN", "Maharashtra", 19.0330, 73.0297, ("navi mumbai",)),
    ("Thane, Maharashtra", "IN", "Maharashtra", 19.2183, 72.9781, ("thane",)),
    ("Nagpur, Maharashtra", "IN", "Maharashtra", 21.1458, 79.0882, ("nagpur",)),
    ("Nashik, Maharashtra", "IN", "Maharashtra", 19.9975, 73.7898, ("nashik",)),
    ("Chennai, Tamil Nadu", "IN", "Tamil Nadu", 13.0827, 80.2707, ("chennai", "madras")),
    ("Coimbatore, Tamil Nadu", "IN", "Tamil Nadu", 11.0168, 76.9558, ("coimbatore",)),
    ("Madurai, Tamil Nadu", "IN", "Tamil Nadu", 9.9252, 78.1198, ("madurai",)),
    ("Kolkata, West Bengal", "IN", "West Bengal", 22.5726, 88.3639, ("kolkata", "calcutta")),
    ("Ahmedabad, Gujarat", "IN", "Gujarat", 23.0225, 72.5714, ("ahmedabad", "gandhinagar")),
    ("Surat, Gujarat", "IN", "Gujarat", 21.1702, 72.8311, ("surat",)),
    ("Vadodara, Gujarat", "IN", "Gujarat", 22.3072, 73.1812, ("vadodara", "baroda")),
    ("Rajkot, Gujarat", "IN", "Gujarat", 22.3039, 70.8022, ("rajkot",)),
    ("Jaipur, Rajasthan", "IN", "Rajasthan", 26.9124, 75.7873, ("jaipur",)),
    ("Jodhpur, Rajasthan", "IN", "Rajasthan", 26.2389, 73.0243, ("jodhpur",)),
    ("Udaipur, Rajasthan", "IN", "Rajasthan", 24.5854, 73.7125, ("udaipur",)),
    ("Indore, Madhya Pradesh", "IN", "Madhya Pradesh", 22.7196, 75.8577, ("indore",)),
    ("Bhopal, Madhya Pradesh", "IN", "Madhya Pradesh", 23.2599, 77.4126, ("bhopal",)),
    ("Kochi, Kerala", "IN", "Kerala", 9.9312, 76.2673, ("kochi", "cochin")),
    ("Thiruvananthapuram, Kerala", "IN", "Kerala", 8.5241, 76.9366, ("thiruvananthapuram", "trivandrum")),
    ("Kozhikode, Kerala", "IN", "Kerala", 11.2588, 75.7804, ("kozhikode", "calicut")),
    ("Bhubaneswar, Odisha", "IN", "Odisha", 20.2961, 85.8245, ("bhubaneswar",)),
    ("Dehradun, Uttarakhand", "IN", "Uttarakhand", 30.3165, 78.0322, ("dehradun",)),
    ("Patna, Bihar", "IN", "Bihar", 25.5941, 85.1376, ("patna",)),
    ("Ranchi, Jharkhand", "IN", "Jharkhand", 23.3441, 85.3096, ("ranchi",)),
    ("Guwahati, Assam", "IN", "Assam", 26.1445, 91.7362, ("guwahati",)),
    ("Panaji, Goa", "IN", "Goa", 15.4909, 73.8278, ("panaji", "goa")),
    ("Visakhapatnam, Andhra Pradesh", "IN", "Andhra Pradesh", 17.6868, 83.2185, ("visakhapatnam", "vizag")),
    ("Vijayawada, Andhra Pradesh", "IN", "Andhra Pradesh", 16.5062, 80.6480, ("vijayawada",)),
    ("Raipur, Chhattisgarh", "IN", "Chhattisgarh", 21.2514, 81.6296, ("raipur",)),
    ("Jammu, J&K", "IN", "Jammu and Kashmir", 32.7266, 74.8570, ("jammu",)),
    ("Srinagar, J&K", "IN", "Jammu and Kashmir", 34.0837, 74.7973, ("srinagar",)),
    ("Puducherry", "IN", "Puducherry", 11.9416, 79.8083, ("puducherry", "pondicherry")),
    ("Agartala, Tripura", "IN", "Tripura", 23.8315, 91.2868, ("agartala",)),
    ("Shillong, Meghalaya", "IN", "Meghalaya", 25.5788, 91.8933, ("shillong",)),
    ("Imphal, Manipur", "IN", "Manipur", 24.8170, 93.9368, ("imphal",)),
    ("Kohima, Nagaland", "IN", "Nagaland", 25.6751, 94.1086, ("kohima", "dimapur")),
    ("Aizawl, Mizoram", "IN", "Mizoram", 23.7271, 92.7176, ("aizawl",)),
    ("Itanagar, Arunachal Pradesh", "IN", "Arunachal Pradesh", 27.0844, 93.6053, ("itanagar",)),
    ("Gangtok, Sikkim", "IN", "Sikkim", 27.3314, 88.6138, ("gangtok",)),
    ("Leh, Ladakh", "IN", "Ladakh", 34.1526, 77.5771, ("leh", "ladakh")),
    ("Port Blair, A&N", "IN", "Andaman and Nicobar Islands", 11.6234, 92.7265, ("port blair",)),
    # United States
    ("San Francisco, CA", "US", "California", 37.7749, -122.4194, ("san francisco", "bay area", "silicon valley")),
    ("Palo Alto, CA", "US", "California", 37.4419, -122.1430, ("palo alto", "menlo park", "stanford")),
    ("Mountain View, CA", "US", "California", 37.3861, -122.0839, ("mountain view", "sunnyvale", "santa clara")),
    ("San Jose, CA", "US", "California", 37.3382, -121.8863, ("san jose",)),
    ("Los Angeles, CA", "US", "California", 34.0522, -118.2437, ("los angeles", "santa monica")),
    ("San Diego, CA", "US", "California", 32.7157, -117.1611, ("san diego",)),
    ("New York City, NY", "US", "New York", 40.7128, -74.0060, ("new york", "nyc", "manhattan", "brooklyn")),
    ("Austin, TX", "US", "Texas", 30.2672, -97.7431, ("austin",)),
    ("Dallas, TX", "US", "Texas", 32.7767, -96.7970, ("dallas",)),
    ("Houston, TX", "US", "Texas", 29.7604, -95.3698, ("houston",)),
    ("Seattle, WA", "US", "Washington", 47.6062, -122.3321, ("seattle", "bellevue", "redmond")),
    ("Boston, MA", "US", "Massachusetts", 42.3601, -71.0589, ("boston", "cambridge, ma")),
    ("Chicago, IL", "US", "Illinois", 41.8781, -87.6298, ("chicago",)),
    ("Denver, CO", "US", "Colorado", 39.7392, -104.9903, ("denver", "boulder")),
    ("Miami, FL", "US", "Florida", 25.7617, -80.1918, ("miami", "tampa", "orlando")),
    ("Atlanta, GA", "US", "Georgia", 33.7490, -84.3880, ("atlanta",)),
    ("Stafford, VA", "US", "Virginia", 38.4221, -77.4083, ("stafford", "arlington", "reston")),
    ("Raleigh, NC", "US", "North Carolina", 35.7796, -78.6382, ("raleigh", "charlotte")),
    ("Philadelphia, PA", "US", "Pennsylvania", 39.9526, -75.1652, ("philadelphia", "pittsburgh")),
    # United Kingdom
    ("London, UK", "GB", "England", 51.5072, -0.1276, ("london",)),
    ("Manchester, UK", "GB", "England", 53.4808, -2.2426, ("manchester", "leeds", "birmingham", "bristol")),
    ("Edinburgh, UK", "GB", "Scotland", 55.9533, -3.1883, ("edinburgh", "glasgow")),
    # Canada
    ("Toronto, Canada", "CA", "Ontario", 43.6532, -79.3832, ("toronto", "ottawa", "waterloo")),
    ("Vancouver, Canada", "CA", "British Columbia", 49.2827, -123.1207, ("vancouver",)),
    ("Montreal, Canada", "CA", "Quebec", 45.5017, -73.5673, ("montreal",)),
    ("Calgary, Canada", "CA", "Alberta", 51.0447, -114.0719, ("calgary", "edmonton")),
    # Europe (Germany, France, Netherlands, Ireland, Switzerland, Spain, Poland)
    ("Berlin, Germany", "DE", "Berlin", 52.5200, 13.4050, ("berlin",)),
    ("Munich, Germany", "DE", "Bavaria", 48.1351, 11.5820, ("munich", "munchen", "münchen")),
    ("Hamburg, Germany", "DE", "Hamburg", 53.5511, 9.9937, ("hamburg",)),
    ("Frankfurt, Germany", "DE", "Hesse", 50.1109, 8.6821, ("frankfurt",)),
    ("Cologne, Germany", "DE", "North Rhine-Westphalia", 50.9375, 6.9603, ("cologne", "köln", "dusseldorf", "düsseldorf")),
    ("Stuttgart, Germany", "DE", "Baden-Wurttemberg", 48.7758, 9.1829, ("stuttgart", "karlsruhe")),
    ("Paris, France", "FR", "Ile-de-France", 48.8566, 2.3522, ("paris", "sophia antipolis", "lyon")),
    ("Amsterdam, Netherlands", "NL", "North Holland", 52.3676, 4.9041, ("amsterdam", "rotterdam", "utrecht")),
    ("Dublin, Ireland", "IE", "Leinster", 53.3498, -6.2603, ("dublin",)),
    ("Zurich, Switzerland", "CH", "Zurich", 47.3769, 8.5417, ("zurich", "zürich", "geneva")),
    # APAC & Middle East
    ("Singapore", "SG", "Singapore", 1.3521, 103.8198, ("singapore",)),
    ("Dubai, UAE", "AE", "Dubai", 25.2048, 55.2708, ("dubai",)),
    ("Abu Dhabi, UAE", "AE", "Abu Dhabi", 24.4539, 54.3773, ("abu dhabi",)),
    ("Sharjah, UAE", "AE", "Sharjah", 25.3463, 55.4209, ("sharjah",)),
    ("Sydney, Australia", "AU", "New South Wales", -33.8688, 151.2093, ("sydney",)),
    ("Melbourne, Australia", "AU", "Victoria", -37.8136, 144.9631, ("melbourne",)),
    ("Brisbane, Australia", "AU", "Queensland", -27.4705, 153.0260, ("brisbane",)),
    ("Perth, Australia", "AU", "Western Australia", -31.9505, 115.8605, ("perth",)),
    ("Tokyo, Japan", "JP", "Tokyo", 35.6762, 139.6503, ("tokyo",)),
]

POPULAR_LOCATION_HUBS: list[str] = [
    "Mohali, Punjab",
    "Chandigarh",
    "Ludhiana, Punjab",
    "Bengaluru, Karnataka",
    "New Delhi, Delhi",
    "Gurugram, Haryana",
    "Noida, UP",
    "Hyderabad, Telangana",
    "Pune, Maharashtra",
    "Mumbai, Maharashtra",
    "Chennai, Tamil Nadu",
    "San Francisco, CA",
    "Austin, TX",
    "New York City, NY",
    "London, UK",
    "Singapore",
    "Dubai, UAE",
]

COUNTRY_NAME_ALIASES: dict[str, tuple[str, ...]] = {
    "IN": ("india", "bharat"),
    "US": ("united states", "usa", "u.s.", "california", "texas", "new york", "stafford county", "virginia", "massachusetts", "washington", "illinois", "florida", "georgia", "colorado"),
    "GB": ("united kingdom", "uk", "england", "scotland", "wales", "london"),
    "CA": ("canada", "ontario", "british columbia", "quebec", "alberta"),
    "DE": ("germany", "deutschland", "bavaria", "nrw", "baden-württemberg"),
    "AE": ("uae", "united arab emirates", "dubai", "abu dhabi", "sharjah"),
    "SG": ("singapore",),
    "AU": ("australia", "new south wales", "victoria", "queensland"),
    "FR": ("france", "paris", "sophia antipolis"),
    "NL": ("netherlands", "holland", "amsterdam"),
    "IE": ("ireland", "dublin"),
    "CH": ("switzerland", "zurich", "zürich"),
    "ES": ("spain", "madrid", "barcelona"),
    "IT": ("italy", "milan", "rome"),
    "PL": ("poland", "warsaw", "krakow"),
    "SE": ("sweden", "stockholm"),
}

INDIA_STATES_LOWER: dict[str, str] = {
    state.lower(): state for state in LOCATION_CATALOG["IN"]["states"]
}


def classify_workplace(
    workplace_type: str | None,
    location: str | None,
    title: str | None = None,
) -> str:
    """Normalize a listing into 'remote', 'hybrid', or 'onsite'."""
    wp = (workplace_type or "").strip().lower()
    loc = (location or "").strip().lower()
    ttl = (title or "").strip().lower()
    combined = f"{wp} | {loc} | {ttl}"

    if "hybrid" in combined:
        return "hybrid"
    if any(
        kw in combined
        for kw in ("remote", "work from home", "wfh", "anywhere", "worldwide", "distributed")
    ):
        return "remote"
    if wp in {"onsite", "on-site", "in-office", "office"}:
        return "onsite"
    if loc:
        return "onsite"
    return "remote"


def resolve_city_coordinates(location_text: str | None) -> tuple[str, float, float] | None:
    """Find the best matching curated hub (label, lat, lon) from a location string."""
    if not location_text:
        return None
    low = location_text.strip().lower()
    if not low:
        return None

    best: tuple[int, str, float, float] | None = None
    for label, _cc, _st, lat, lon, aliases in CITY_HUBS:
        for alias in aliases:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            if re.search(pattern, low):
                score = len(alias)
                if label.lower() == "punjab, india" and any(
                    city_a in low for city_a in ("mohali", "ludhiana", "jalandhar", "amritsar", "patiala", "zirakpur")
                ):
                    continue
                if best is None or score > best[0]:
                    best = (score, label, lat, lon)
    if best is None:
        # Match state name fallback from catalog
        for country_code, c_data in LOCATION_CATALOG.items():
            for st_name, st_cities in c_data["states"].items():
                if st_name.lower() in low and st_cities:
                    first_city = st_cities[0].lower()
                    for label, _cc, _st, lat, lon, aliases in CITY_HUBS:
                        if first_city in aliases or first_city in label.lower():
                            return label, lat, lon
        return None
    return best[1], best[2], best[3]


def infer_location_country_and_state(location_text: str | None) -> tuple[str | None, str | None]:
    """Infer ISO country code (IN, US, GB, DE, etc.) and state/region name from location string."""
    if not location_text:
        return None, None
    low = location_text.strip().lower()
    if not low or low in {"remote", "anywhere", "worldwide", "distributed"}:
        return None, None

    # First check explicit city hubs (most accurate)
    best_len = -1
    matched_cc: str | None = None
    matched_state: str | None = None
    for label, cc, st, _lat, _lon, aliases in CITY_HUBS:
        for alias in aliases:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            if re.search(pattern, low) and len(alias) > best_len:
                best_len = len(alias)
                matched_cc = cc
                matched_state = st
    if matched_cc:
        return matched_cc, matched_state

    # Check Indian state names directly (handles all 28 states + 8 UTs)
    for st_low, st_name in INDIA_STATES_LOWER.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(st_low)}(?![a-z0-9])", low):
            return "IN", st_name

    # Check US 2-letter state suffix patterns like "Austin, TX" or ", CA"
    if re.search(r",\s*(al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy)\b", low):
        return "US", None

    # Check country/region keywords
    for cc, aliases in COUNTRY_NAME_ALIASES.items():
        for alias in aliases:
            if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", low):
                return cc, None

    return None, None


def reverse_geocode_coords(lat: float, lon: float) -> tuple[str, str, str, float, float]:
    """Snap browser GPS coordinates to nearest hub -> (label, country_code, state, lat, lon)."""
    nearest_label = f"{lat:.2f}, {lon:.2f}"
    nearest_cc = "IN"
    nearest_state = ""
    nearest_lat = lat
    nearest_lon = lon
    best_dist = 1e9
    for label, cc, st, h_lat, h_lon, _ in CITY_HUBS:
        if label.startswith("Punjab,"):
            continue
        dist = haversine_km(lat, lon, h_lat, h_lon)
        if dist < best_dist:
            best_dist = dist
            if dist <= 150.0:
                nearest_label = label
                nearest_cc = cc
                nearest_state = st
                nearest_lat = h_lat
                nearest_lon = h_lon
    return nearest_label, nearest_cc, nearest_state, nearest_lat, nearest_lon


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(r * c, 1)


def _clean_city_tokens(text: str | None) -> list[str]:
    if not text:
        return []
    parts = [p.strip().lower() for p in re.split(r"[,;/|\-]+", text) if p.strip()]
    return [
        p
        for p in parts
        if p not in {"india", "usa", "us", "uk", "remote", "onsite", "hybrid", "all"}
    ]


def estimate_distance_km(
    anchor_location: str | None,
    job_location: str | None,
    anchor_coords: tuple[float, float] | None = None,
) -> float | None:
    """Estimate geographic distance (km) between user's anchor city and a job's location."""
    if not job_location:
        return None

    anchor_resolved = resolve_city_coordinates(anchor_location) if anchor_location else None
    job_resolved = resolve_city_coordinates(job_location)

    if anchor_coords and job_resolved:
        return haversine_km(anchor_coords[0], anchor_coords[1], job_resolved[1], job_resolved[2])

    if anchor_resolved and job_resolved:
        if anchor_resolved[0] == job_resolved[0]:
            return 2.0
        return haversine_km(
            anchor_resolved[1], anchor_resolved[2], job_resolved[1], job_resolved[2]
        )

    anchor_tokens = _clean_city_tokens(anchor_location)
    job_low = job_location.lower()
    if anchor_tokens and any(tok in job_low for tok in anchor_tokens if len(tok) >= 3):
        return 2.0

    return None


def matches_onsite_location(
    *,
    anchor_country: str | None,
    anchor_state: str | None,
    anchor_city: str | None,
    job_location: str | None,
    workplace: str,
    radius_km: int | None,
) -> tuple[bool, float | None]:
    """
    Strict Country + State + Distance evaluation for onsite/hybrid listings.
    - NEVER leaks foreign jobs (e.g. Germany/US onsite) into India (or vice versa),
      even when radius_km is 0 (Whole Country) or -1 (Whole State).
    - radius_km > 0: within radius_km of anchor_city (or anchor_state capital).
    - radius_km == -1: anywhere inside anchor_state (same country).
    - radius_km == 0: anywhere inside anchor_country.
    """
    if workplace == "remote":
        return False, None

    target_cc = (anchor_country or "").strip().upper()
    if not target_cc or target_cc == "ALL":
        target_cc, _ = infer_location_country_and_state(
            ", ".join(p for p in [anchor_city, anchor_state] if p)
        )
        target_cc = target_cc or "IN"

    job_cc, job_state = infer_location_country_and_state(job_location)

    # STRICT COUNTRY ISOLATION:
    if target_cc != "ALL":
        if job_cc is not None and job_cc != target_cc:
            return False, None
        # If country could not be identified on job_location at all, reject unless anchor_state/city text matches
        if job_cc is None:
            job_low = (job_location or "").lower()
            text_hints = _clean_city_tokens(anchor_city) + _clean_city_tokens(anchor_state)
            if not (text_hints and any(tok in job_low for tok in text_hints if len(tok) >= 3)):
                return False, None

    anchor_text = ", ".join(p for p in [anchor_city, anchor_state] if p) or (
        LOCATION_CATALOG.get(target_cc, {}).get("name") or target_cc
    )
    dist = estimate_distance_km(anchor_text, job_location)

    # Whole Country mode (radius_km == 0)
    if radius_km == 0:
        return True, dist

    # Whole State mode (radius_km == -1)
    if radius_km == -1 and anchor_state:
        st_low = anchor_state.strip().lower()
        if job_state and job_state.lower() == st_low:
            return True, dist
        if job_location and st_low in job_location.lower():
            return True, dist
        # Allow nearby tricity/cross-border within 60km of the state hub (e.g. Chandigarh/Panchkula for Punjab)
        if dist is not None and dist <= 60.0:
            return True, dist
        return False, dist

    # Radius mode (e.g. 25, 50, 100, 150 km)
    eff_radius = radius_km if (radius_km is not None and radius_km > 0) else 100
    if dist is not None:
        return dist <= float(eff_radius), dist

    job_low = (job_location or "").lower()
    anchor_tokens = _clean_city_tokens(anchor_city) + _clean_city_tokens(anchor_state)
    if anchor_tokens and any(tok in job_low for tok in anchor_tokens if len(tok) >= 3):
        return True, 5.0

    return False, None


def matches_location_within_radius(
    anchor_location: str | None,
    job_location: str | None,
    workplace: str,
    radius_km: int | None,
    anchor_coords: tuple[float, float] | None = None,
) -> tuple[bool, float | None]:
    """Backward-compatible wrapper enforcing strict country isolation + radius checks."""
    cc, st = infer_location_country_and_state(anchor_location)
    return matches_onsite_location(
        anchor_country=cc or "ALL",
        anchor_state=st,
        anchor_city=anchor_location,
        job_location=job_location,
        workplace=workplace,
        radius_km=radius_km if radius_km is not None else 100,
    )


def get_job_map_point(
    anchor_location: str | None,
    job_location: str | None,
    anchor_coords: tuple[float, float] | None = None,
) -> dict[str, Any] | None:
    """Return relative x, y coordinates in [-1, 1] around anchor for the SVG nearby radar."""
    anchor_resolved = resolve_city_coordinates(anchor_location) if anchor_location else None
    job_resolved = resolve_city_coordinates(job_location)

    if anchor_coords:
        a_lat, a_lon = anchor_coords
    elif anchor_resolved:
        a_lat, a_lon = anchor_resolved[1], anchor_resolved[2]
    else:
        return None

    if not job_resolved:
        return None

    d_lat = job_resolved[1] - a_lat
    d_lon = job_resolved[2] - a_lon
    dist = haversine_km(a_lat, a_lon, job_resolved[1], job_resolved[2])
    return {
        "label": job_resolved[0],
        "lat": job_resolved[1],
        "lon": job_resolved[2],
        "delta_lat": round(d_lat, 4),
        "delta_lon": round(d_lon, 4),
        "distance_km": dist,
    }


def infer_country_code(location_text: str | None) -> str:
    """Infer lowercase 2-letter country code for SerpAPI/Adzuna search queries."""
    cc, _ = infer_location_country_and_state(location_text)
    if cc:
        return cc.lower()
    return "in"


def get_nearby_search_cities(anchor_location: str | None, radius_km: int = 100) -> list[str]:
    """Return the anchor city plus adjacent metro cities within radius_km (same country) for broader local search."""
    if not anchor_location or not anchor_location.strip():
        return []
    cleaned = anchor_location.strip()
    if cleaned.lower() in {"remote", "anywhere", "worldwide"}:
        return []
    anchor_cc, _ = infer_location_country_and_state(cleaned)
    resolved = resolve_city_coordinates(cleaned)
    results: list[str] = [cleaned]
    if not resolved:
        return results

    anchor_label, a_lat, a_lon = resolved
    if anchor_label.lower() != cleaned.lower() and anchor_label not in results:
        results[0] = anchor_label

    eff_radius = max(radius_km if radius_km > 0 else 100, 40)
    nearby_with_dist: list[tuple[float, str]] = []
    for label, cc, _st, h_lat, h_lon, _ in CITY_HUBS:
        if label == anchor_label or label.startswith("Punjab,"):
            continue
        if anchor_cc and cc != anchor_cc:
            continue
        dist = haversine_km(a_lat, a_lon, h_lat, h_lon)
        if 0 < dist <= float(min(eff_radius, 120)):
            nearby_with_dist.append((dist, label))
    nearby_with_dist.sort(key=lambda pair: pair[0])
    for _, label in nearby_with_dist[:2]:
        if label not in results:
            results.append(label)
    return results
