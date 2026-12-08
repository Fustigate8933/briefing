"""Weather source: Open-Meteo (no key, no LLM)."""
import logging
from datetime import datetime

import httpx

from sources import Item, register_source


logger = logging.getLogger(__name__)


class WeatherSource:
    """Open-Meteo weather source."""
    name = "weather"
    dedup = False
    
    async def fetch(self, cfg: dict) -> list[Item]:
        """Fetch today's weather. Returns [] on failure."""
        try:
            location = cfg.get("location", {})
            lat = location.get("latitude")
            lon = location.get("longitude")
            units = location.get("units", "metric")
            
            if lat is None or lon is None:
                logger.warning("Weather: missing lat/long in config")
                return []
            
            params = {
                "latitude": lat,
                "longitude": lon,
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weathercode",
                "timezone": "auto",
                "temperature_unit": "celsius" if units == "metric" else "fahrenheit"
            }
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params=params
                )
                resp.raise_for_status()
                data = resp.json()
            
            # Extract today's forecast (first day)
            daily = data.get("daily", {})
            temp_max = daily.get("temperature_2m_max", [None])[0]
            temp_min = daily.get("temperature_2m_min", [None])[0]
            precip = daily.get("precipitation_probability_max", [None])[0]
            code = daily.get("weathercode", [None])[0]
            
            # Simple weather code mapping
            condition = _weather_condition(code)
            
            temp_unit = "°C" if units == "metric" else "°F"
            summary = (
                f"High: {temp_max}{temp_unit}, Low: {temp_min}{temp_unit}, "
                f"{condition}, Precipitation: {precip}%"
            )
            
            return [Item(
                id="today",
                source="weather",
                title="Today's Weather",
                summary=summary,
                url=None,
                timestamp=datetime.utcnow().isoformat(),
                _dedup=False
            )]
            
        except Exception as e:
            logger.error(f"Weather fetch failed: {e}")
            return []


def _weather_condition(code: int | None) -> str:
    """Map WMO weather code to readable condition."""
    if code is None:
        return "Unknown"
    
    # Simplified WMO code mapping
    if code == 0:
        return "Clear"
    elif code in (1, 2, 3):
        return "Partly Cloudy"
    elif code in (45, 48):
        return "Foggy"
    elif code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "Rainy"
    elif code in (71, 73, 75, 77, 85, 86):
        return "Snowy"
    elif code in (95, 96, 99):
        return "Thunderstorm"
    else:
        return "Cloudy"


# Register the source
weather = WeatherSource()
register_source(weather)
