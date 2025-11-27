import sys
from typing import Any
import httpx
from mcp.server.fastmcp import FastMCP
import logging

# Configure logging to stderr so MCP host can capture it (similar to previous prints)
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
logger = logging.getLogger(__name__)

mcp = FastMCP("weather")

# Constants
NWS_API_BASE = "https://api.weather.gov"
USER_AGENT = "weather-app/1.0"


async def make_nws_request(url: str) -> dict[str, Any] | None:
    headers = {"User-Agent": USER_AGENT,
               "Accept": "application/geo+json"

               }
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            response = await client.get(f"{url}", headers=headers)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as err:
            # Log exception including traceback so host logs show details
            logger.exception("NWS API request failed: %s", err)
            return None


def format_alert(feature: dict) -> str:
    """Format an alert feature into a readable string."""
    props = feature["properties"]
    return f"""
Event: {props.get('event', 'Unknown')}
Area: {props.get('areaDesc', 'Unknown')}
Severity: {props.get('severity', 'Unknown')}
Description: {props.get('description', 'No description available')}
Instructions: {props.get('instruction', 'No specific instructions provided')}
"""


@mcp.tool()
async def get_alerts(state: str) -> str:
    """Get weather alerts for a US state.
    Args:
        state: Two-letter US state code (e.g. CA, NY)
    """
    logger.info("Get alerts tool called for state=%s", state)

    url = f"{NWS_API_BASE}/alerts/active/area/{state}"
    data = await make_nws_request(url)

    if not data or "features" not in data:
        return f"No active alerts for {state.upper()}."

    if not data["features"]:
        return f"No active alerts for {state.upper()}."

    alerts = [format_alert(feature) for feature in data["features"]]
    return "\n----\n".join(alerts)


@mcp.tool()
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location.

       Args:
       	latitude: Latitude of the location (recommended: up to 4 decimal places)
       	longitude: Longitude of the location (recommended: up to 4 decimal places)
       """
    logger.info("Get Forecast tool called for lat=%s lon=%s", latitude, longitude)

    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_nws_request(points_url)

    if not points_data:
        return "Could not retrieve forecast data for the given location."

    forecast_url = points_data["properties"]["forecast"]
    forecast_data = await make_nws_request(forecast_url)

    if not forecast_data:
        return "Could not retrieve forecast data for the given location."

    periods = forecast_data["properties"]["periods"]
    forecasts = []

    for period in periods[:5]:  # Limit to next 5 periods
        forecast = f"""
        {period['name']}:
        Temperature: {period['temperature']}°{period['temperatureUnit']}
        Wind: {period['windSpeed']} {period['windDirection']}
        Forecast: {period['detailedForecast']}
        """

        forecasts.append(forecast)
    return "\n----\n".join(forecasts)


def main():
    # Initialize and run the server
    logger.info("Starting Weather MCP server...")
    mcp.run(transport='stdio')


if __name__ == "__main__":
    main()
