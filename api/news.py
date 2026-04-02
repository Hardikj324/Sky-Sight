from fastapi import APIRouter, HTTPException, Depends
from backend.config import settings
from backend.api.alerts import get_current_user # To protect route if needed, or open to all
import httpx

router = APIRouter(prefix="/news", tags=["news"])

@router.get("/{location}")
async def get_weather_news(location: str):
    """
    Fetch recent news articles about weather in a specific location
    using GNews API.
    """
    api_key = settings.NEWS_API_KEY
    if not api_key or api_key == "get_your_gnews_api_key":
        # We can return mock data or throw an error. Returning mock data for safety until they add a key!
        return {
            "articles": [
                {
                    "title": f"Recent storms hit {location} hard over the weekend.",
                    "description": "Local officials warn of continued flood risks...",
                    "url": "https://example.com/news/1",
                    "image": "https://images.unsplash.com/photo-1561484930-998b6a7b22e8?q=80&w=400&auto=format&fit=crop",
                    "source": {"name": "Weather Local"}
                },
                {
                    "title": f"Heatwave expected to break records in {location}.",
                    "description": "Residents are advised to stay indoors as temperatures soar.",
                    "url": "https://example.com/news/2",
                    "image": "https://images.unsplash.com/photo-1504370805625-d32c54b16100?q=80&w=400&auto=format&fit=crop",
                    "source": {"name": "National News"}
                }
            ]
        }

    # Query GNews for location + "weather"
    query = f"{location} weather"
    url = f"https://gnews.io/api/v4/search?q={query}&apikey={api_key}&lang=en&max=10"
    
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to fetch news from provider.")
            
        data = response.json()
        return {"articles": data.get("articles", [])}
