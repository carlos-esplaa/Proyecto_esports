import asyncio
from datetime import datetime, timedelta
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential


class RiotAPIClient:
    REGIONAL_URLS = {
        "americas": "https://americas.api.riotgames.com",
        "europe": "https://europe.api.riotgames.com",
        "asia": "https://asia.api.riotgames.com",
        "esports": "https://esports.api.riotgames.com",
    }

    PLATFORM_URLS = {
        "euw1": "https://euw1.api.riotgames.com",
        "eun1": "https://eun1.api.riotgames.com",
        "na1": "https://na1.api.riotgames.com",
        "kr": "https://kr.api.riotgames.com",
        "br1": "https://br1.api.riotgames.com",
        "la1": "https://la1.api.riotgames.com",
        "la2": "https://la2.api.riotgames.com",
        "oc1": "https://oc1.api.riotgames.com",
        "tr1": "https://tr1.api.riotgames.com",
        "ru": "https://ru.api.riotgames.com",
        "jp1": "https://jp1.api.riotgames.com",
        "ph2": "https://ph2.api.riotgames.com",
        "sg2": "https://sg2.api.riotgames.com",
        "th2": "https://th2.api.riotgames.com",
        "tw2": "https://tw2.api.riotgames.com",
        "vn2": "https://vn2.api.riotgames.com",
    }

    def __init__(
        self,
        api_key: str,
        requests_per_second: int = 20,
        requests_per_2min: int = 100,
    ):
        self.api_key = api_key
        self.headers = {"X-Riot-Token": api_key}
        self._semaphore = asyncio.Semaphore(requests_per_second)
        self._request_times: list[datetime] = []
        self._requests_per_2min = requests_per_2min
        self._client = httpx.AsyncClient(timeout=30.0, headers=self.headers)

    async def close(self):
        await self._client.aclose()

    async def _wait_for_rate_limit(self):
        now = datetime.now()
        cutoff = now - timedelta(minutes=2)
        self._request_times = [t for t in self._request_times if t > cutoff]
        if len(self._request_times) >= self._requests_per_2min:
            oldest = self._request_times[0]
            wait_time = (oldest - cutoff).total_seconds() + 0.5
            if wait_time > 0:
                await asyncio.sleep(wait_time)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    async def _request(self, url: str) -> dict:
        async with self._semaphore:
            await self._wait_for_rate_limit()
            response = await self._client.get(url)
            self._request_times.append(datetime.now())

            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 5))
                await asyncio.sleep(retry_after)
                raise httpx.HTTPStatusError(
                    "Rate limited", request=response.request, response=response
                )

            response.raise_for_status()
            return response.json()

    def _regional_url(self, region: str, endpoint: str) -> str:
        base = self.REGIONAL_URLS.get(region)
        if not base:
            raise ValueError(f"Unknown region: {region}")
        return f"{base}{endpoint}"

    def _platform_url(self, platform: str, endpoint: str) -> str:
        base = self.PLATFORM_URLS.get(platform)
        if not base:
            raise ValueError(f"Unknown platform: {platform}")
        return f"{base}{endpoint}"

    # ── League of Legends ──

    async def get_account_by_riot_id(
        self, region: str, game_name: str, tag_line: str
    ) -> dict:
        url = self._regional_url(
            region, f"/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
        )
        return await self._request(url)

    async def get_summoner_by_puuid(self, platform: str, puuid: str) -> dict:
        url = self._platform_url(
            platform, f"/lol/summoner/v4/summoners/by-puuid/{puuid}"
        )
        return await self._request(url)

    async def get_summoner_by_id(self, platform: str, summoner_id: str) -> dict:
        url = self._platform_url(
            platform, f"/lol/summoner/v4/summoners/{summoner_id}"
        )
        return await self._request(url)

    async def get_league_entries(self, platform: str, puuid: str) -> list:
        url = self._platform_url(
            platform, f"/lol/league/v4/entries/by-summoner/{puuid}"
        )
        return await self._request(url)

    async def get_challenger_league(
        self, platform: str, queue: str = "RANKED_SOLO_5x5"
    ) -> dict:
        url = self._platform_url(
            platform, f"/lol/league/v4/challengerleagues/by-queue/{queue}"
        )
        return await self._request(url)

    async def get_grandmaster_league(
        self, platform: str, queue: str = "RANKED_SOLO_5x5"
    ) -> dict:
        url = self._platform_url(
            platform, f"/lol/league/v4/grandmasterleagues/by-queue/{queue}"
        )
        return await self._request(url)

    async def get_master_league(
        self, platform: str, queue: str = "RANKED_SOLO_5x5"
    ) -> dict:
        url = self._platform_url(
            platform, f"/lol/league/v4/masterleagues/by-queue/{queue}"
        )
        return await self._request(url)

    async def get_match_ids_by_puuid(
        self,
        region: str,
        puuid: str,
        count: int = 20,
        queue: int | None = 420,
        start: int = 0,
    ) -> list[str]:
        params = f"?count={count}&start={start}"
        if queue is not None:
            params += f"&queue={queue}"
        url = self._regional_url(
            region, f"/lol/match/v5/matches/by-puuid/{puuid}/ids{params}"
        )
        return await self._request(url)

    async def get_match_detail(self, region: str, match_id: str) -> dict:
        url = self._regional_url(region, f"/lol/match/v5/matches/{match_id}")
        return await self._request(url)

    async def get_match_timeline(self, region: str, match_id: str) -> dict:
        url = self._regional_url(
            region, f"/lol/match/v5/matches/{match_id}/timeline"
        )
        return await self._request(url)

    # ── Valorant ──

    async def get_val_match_ids_by_puuid(
        self, region: str, puuid: str
    ) -> dict:
        url = self._regional_url(
            region, f"/val/match/v1/matchlists/by-puuid/{puuid}"
        )
        return await self._request(url)

    async def get_val_match_detail(self, region: str, match_id: str) -> dict:
        url = self._regional_url(region, f"/val/match/v1/matches/{match_id}")
        return await self._request(url)

    async def get_val_content(self, platform: str, locale: str = "en-US") -> dict:
        url = self._platform_url(
            platform, f"/val/content/v1/contents?locale={locale}"
        )
        return await self._request(url)
