from __future__ import annotations

import math
import re
from typing import Any

# Curated city & tech-hub coordinates (lat, lon) for zero-key radius matching.
# Tuple format: (display_label, lat, lon, aliases)
CITY_HUBS: list[tuple[str, float, float, tuple[str, ...]]] = [
    # Chandigarh Tricity & Punjab
    ("Mohali, Punjab", 30.7046, 76.7179, ("mohali", "sahibzada ajit singh nagar", "sas nagar")),
    ("Chandigarh", 30.7333, 76.7794, ("chandigarh", "chd")),
    ("Zirakpur, Punjab", 30.6425, 76.8173, ("zirakpur",)),
    ("Panchkula, Haryana", 30.6942, 76.8606, ("panchkula",)),
    ("Kharar, Punjab", 30.7463, 76.6469, ("kharar",)),
    ("Dera Bassi, Punjab", 30.5973, 76.8439, ("dera bassi", "derabassi")),
    ("Rajpura, Punjab", 30.4840, 76.5940, ("rajpura",)),
    ("Patiala, Punjab", 30.3398, 76.3869, ("patiala",)),
    ("Ambala, Haryana", 30.3782, 76.7767, ("ambala",)),
    ("Ludhiana, Punjab", 30.9010, 75.8573, ("ludhiana",)),
    ("Jalandhar, Punjab", 31.3260, 75.5762, ("jalandhar",)),
    ("Amritsar, Punjab", 31.6340, 74.8723, ("amritsar",)),
    ("Baddi, HP", 30.9578, 76.7914, ("baddi",)),
    ("Shimla, HP", 31.1048, 77.1734, ("shimla",)),
    ("Punjab, India", 30.7046, 76.7179, ("punjab",)),
    # Delhi NCR
    ("New Delhi, India", 28.6139, 77.2090, ("new delhi", "delhi")),
    ("Gurugram, Haryana", 28.4595, 77.0266, ("gurugram", "gurgaon")),
    ("Noida, UP", 28.5355, 77.3910, ("noida", "greater noida")),
    ("Faridabad, Haryana", 28.4089, 77.3178, ("faridabad",)),
    ("Ghaziabad, UP", 28.6692, 77.4538, ("ghaziabad",)),
    ("Delhi NCR", 28.5600, 77.2000, ("delhi ncr", "ncr")),
    # Major Indian Tech Hubs
    ("Bengaluru, Karnataka", 12.9716, 77.5946, ("bengaluru", "bangalore", "blr")),
    ("Hyderabad, Telangana", 17.3850, 78.4867, ("hyderabad", "hyd", "secunderabad")),
    ("Pune, Maharashtra", 18.5204, 73.8567, ("pune", "pimpri", "chinchwad")),
    ("Mumbai, Maharashtra", 19.0760, 72.8777, ("mumbai", "bombay")),
    ("Navi Mumbai, Maharashtra", 19.0330, 73.0297, ("navi mumbai",)),
    ("Thane, Maharashtra", 19.2183, 72.9781, ("thane",)),
    ("Chennai, Tamil Nadu", 13.0827, 80.2707, ("chennai", "madras")),
    ("Kolkata, West Bengal", 22.5726, 88.3639, ("kolkata", "calcutta")),
    ("Ahmedabad, Gujarat", 23.0225, 72.5714, ("ahmedabad", "gandhinagar")),
    ("Jaipur, Rajasthan", 26.9124, 75.7873, ("jaipur",)),
    ("Indore, MP", 22.7196, 75.8577, ("indore",)),
    ("Kochi, Kerala", 9.9312, 76.2673, ("kochi", "cochin")),
    ("Thiruvananthapuram, Kerala", 8.5241, 76.9366, ("thiruvananthapuram", "trivandrum")),
    ("Coimbatore, Tamil Nadu", 11.0168, 76.9558, ("coimbatore",)),
    ("Bhubaneswar, Odisha", 20.2961, 85.8245, ("bhubaneswar",)),
    ("Lucknow, UP", 26.8467, 80.9462, ("lucknow",)),
    ("Surat, Gujarat", 21.1702, 72.8311, ("surat",)),
    ("Nagpur, Maharashtra", 21.1458, 79.0882, ("nagpur",)),
    # Global Hubs
    (
        "San Francisco, CA",
        37.7749,
        -122.4194,
        ("san francisco", "bay area", "silicon valley"),
    ),
    ("Palo Alto, CA", 37.4419, -122.1430, ("palo alto", "menlo park", "stanford")),
    ("Mountain View, CA", 37.3861, -122.0839, ("mountain view", "sunnyvale", "santa clara")),
    ("San Jose, CA", 37.3382, -121.8863, ("san jose",)),
    ("New York, NY", 40.7128, -74.0060, ("new york", "nyc", "manhattan", "brooklyn")),
    ("Seattle, WA", 47.6062, -122.3321, ("seattle", "bellevue", "redmond")),
    ("Austin, TX", 30.2672, -97.7431, ("austin",)),
    ("Boston, MA", 42.3601, -71.0589, ("boston", "cambridge, ma")),
    ("Los Angeles, CA", 34.0522, -118.2437, ("los angeles", "santa monica")),
    ("Chicago, IL", 41.8781, -87.6298, ("chicago",)),
    ("Denver, CO", 39.7392, -104.9903, ("denver",)),
    ("Miami, FL", 25.7617, -80.1918, ("miami",)),
    ("Atlanta, GA", 33.7490, -84.3880, ("atlanta",)),
    ("London, UK", 51.5072, -0.1276, ("london",)),
    ("Dublin, Ireland", 53.3498, -6.2603, ("dublin",)),
    ("Berlin, Germany", 52.5200, 13.4050, ("berlin",)),
    ("Munich, Germany", 48.1351, 11.5820, ("munich", "munchen")),
    ("Amsterdam, Netherlands", 52.3676, 4.9041, ("amsterdam",)),
    ("Paris, France", 48.8566, 2.3522, ("paris",)),
    ("Zurich, Switzerland", 47.3769, 8.5417, ("zurich",)),
    ("Toronto, Canada", 43.6532, -79.3832, ("toronto",)),
    ("Vancouver, Canada", 49.2827, -123.1207, ("vancouver",)),
    ("Singapore", 1.3521, 103.8198, ("singapore",)),
    ("Dubai, UAE", 25.2048, 55.2708, ("dubai",)),
    ("Sydney, Australia", -33.8688, 151.2093, ("sydney",)),
    ("Melbourne, Australia", -37.8136, 144.9631, ("melbourne",)),
    ("Tokyo, Japan", 35.6762, 139.6503, ("tokyo",)),
]

POPULAR_LOCATION_HUBS: list[str] = [
    "Mohali, Punjab",
    "Chandigarh",
    "Bengaluru, Karnataka",
    "Delhi NCR",
    "Gurugram, Haryana",
    "Noida, UP",
    "Hyderabad, Telangana",
    "Pune, Maharashtra",
    "Mumbai, Maharashtra",
    "Chennai, Tamil Nadu",
    "San Francisco, CA",
    "New York, NY",
    "London, UK",
    "Singapore",
    "Dubai, UAE",
]

# Country / broad region hints when user filters to an Indian hub vs remote
INDIA_REGION_TOKENS = {
    "india",
    "mohali",
    "chandigarh",
    "punjab",
    "haryana",
    "zirakpur",
    "panchkula",
    "kharar",
    "delhi",
    "ncr",
    "gurugram",
    "gurgaon",
    "noida",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "pune",
    "mumbai",
    "chennai",
    "kolkata",
    "ahmedabad",
    "jaipur",
    "indore",
    "kochi",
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
    for label, lat, lon, aliases in CITY_HUBS:
        for alias in aliases:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            if re.search(pattern, low):
                score = len(alias)
                if best is None or score > best[0]:
                    best = (score, label, lat, lon)
    if best is None:
        return None
    return best[1], best[2], best[3]


def reverse_geocode_coords(lat: float, lon: float) -> tuple[str, float, float]:
    """Snap browser GPS coordinates to nearest known tech hub when within 120 km."""
    nearest_label = f"{lat:.2f}, {lon:.2f}"
    nearest_lat = lat
    nearest_lon = lon
    best_dist = 1e9
    for label, h_lat, h_lon, _ in CITY_HUBS:
        if label.startswith("Punjab,"):
            continue
        dist = haversine_km(lat, lon, h_lat, h_lon)
        if dist < best_dist:
            best_dist = dist
            if dist <= 120.0:
                nearest_label = label
                nearest_lat = h_lat
                nearest_lon = h_lon
    return nearest_label, nearest_lat, nearest_lon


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
    return [p for p in parts if p not in {"india", "usa", "us", "uk", "remote", "onsite", "hybrid"}]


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


def matches_location_within_radius(
    anchor_location: str | None,
    job_location: str | None,
    workplace: str,
    radius_km: int | None,
    anchor_coords: tuple[float, float] | None = None,
) -> tuple[bool, float | None]:
    """
    Determine whether an onsite/hybrid job is nearby relative to anchor_location + radius_km.
    Returns (is_match, distance_km).
    """
    if workplace == "remote":
        return False, None

    dist = estimate_distance_km(anchor_location, job_location, anchor_coords=anchor_coords)

    if not anchor_location or not anchor_location.strip():
        return True, dist
    if radius_km is None or radius_km <= 0:
        return True, dist

    if dist is not None:
        return dist <= float(radius_km), dist

    # Fallback text check for small towns not in CITY_HUBS
    anchor_tokens = _clean_city_tokens(anchor_location)
    job_low = (job_location or "").lower()
    if anchor_tokens and any(tok in job_low for tok in anchor_tokens if len(tok) >= 3):
        return True, 0.0

    return False, None


def get_job_map_point(
    anchor_location: str | None,
    job_location: str | None,
    anchor_coords: tuple[float, float] | None = None,
) -> dict[str, Any] | None:
    """Return relative x, y coordinates in [-1, 1] around anchor for the SVG nearby radar."""
    anchor_resolved = resolve_city_coordinates(anchor_location) if anchor_location else None
    job_resolved = resolve_city_coordinates(job_location) if job_location else None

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
    """Infer ISO-3166-1 alpha-2 country code from city/region text (defaults to 'in' for Indian hubs, else 'us')."""
    if not location_text:
        return "in"
    low = location_text.strip().lower()
    if any(tok in low for tok in INDIA_REGION_TOKENS):
        return "in"
    if any(tok in low for tok in ("uk", "united kingdom", "london", "manchester")):
        return "gb"
    if any(tok in low for tok in ("canada", "toronto", "vancouver", "montreal")):
        return "ca"
    if any(tok in low for tok in ("germany", "berlin", "munich", "frankfurt")):
        return "de"
    if any(tok in low for tok in ("singapore",)):
        return "sg"
    if any(tok in low for tok in ("australia", "sydney", "melbourne")):
        return "au"
    if any(tok in low for tok in ("uae", "dubai", "abu dhabi")):
        return "ae"
    if any(tok in low for tok in ("netherlands", "amsterdam")):
        return "nl"
    return "us"


def get_nearby_search_cities(anchor_location: str | None, radius_km: int = 30) -> list[str]:
    """Return the anchor city plus adjacent metro cities within radius_km for broader local search."""
    if not anchor_location or not anchor_location.strip():
        return []
    cleaned = anchor_location.strip()
    if cleaned.lower() in {"remote", "anywhere", "worldwide"}:
        return []
    resolved = resolve_city_coordinates(cleaned)
    results: list[str] = [cleaned]
    if not resolved or radius_km <= 0:
        return results

    anchor_label, a_lat, a_lon = resolved
    if anchor_label.lower() != cleaned.lower() and anchor_label not in results:
        results[0] = anchor_label

    nearby_with_dist: list[tuple[float, str]] = []
    for label, h_lat, h_lon, _ in CITY_HUBS:
        if label == anchor_label or label.startswith("Punjab,") or label == "Delhi NCR":
            continue
        dist = haversine_km(a_lat, a_lon, h_lat, h_lon)
        if 0 < dist <= float(max(radius_km, 25)):
            nearby_with_dist.append((dist, label))
    nearby_with_dist.sort(key=lambda pair: pair[0])
    for _, label in nearby_with_dist[:2]:
        if label not in results:
            results.append(label)
    return results

