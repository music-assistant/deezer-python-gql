"""Tests for the deezer-python-gql client.

Organized into three layers:
1. Client setup — import, instantiation, codegen method presence
2. Auth flow — JWT acquisition, refresh, token parsing (mocked HTTP)
3. Error handling — HTTP errors, invalid responses, GraphQL errors (mocked HTTP)
4. Model smoke tests — one per query, verifying fixtures parse correctly
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any, Self, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import ClientSession, CookieJar
from pydantic import ValidationError
from yarl import URL

from deezer_python_gql import DeezerGQLClient
from deezer_python_gql.base_client import (
    DeezerBaseClient,
    GQLResponse,
    GraphQLClientAuthError,
    GraphQLClientGraphQLMultiError,
    GraphQLClientHttpError,
    GraphQLClientInvalidResponseError,
)
from deezer_python_gql.generated.add_album_to_favorite import AddAlbumToFavorite
from deezer_python_gql.generated.add_artist_to_favorite import AddArtistToFavorite
from deezer_python_gql.generated.add_audiobook_to_favorite import AddAudiobookToFavorite
from deezer_python_gql.generated.add_playlist_to_favorite import AddPlaylistToFavorite
from deezer_python_gql.generated.add_podcast_to_favorite import AddPodcastToFavorite
from deezer_python_gql.generated.add_track_to_favorite import AddTrackToFavorite
from deezer_python_gql.generated.add_tracks_to_playlist import AddTracksToPlaylist
from deezer_python_gql.generated.ban_artist_from_recommendation import (
    BanArtistFromRecommendation,
)
from deezer_python_gql.generated.ban_track_from_recommendation import (
    BanTrackFromRecommendation,
)
from deezer_python_gql.generated.bookmark_podcast_episode import BookmarkPodcastEpisode
from deezer_python_gql.generated.create_playlist import CreatePlaylist
from deezer_python_gql.generated.delete_playlist import DeletePlaylist
from deezer_python_gql.generated.enums import MediaTypeInput, PodcastType, RepeatModeInput
from deezer_python_gql.generated.get_album import GetAlbum
from deezer_python_gql.generated.get_artist import GetArtist
from deezer_python_gql.generated.get_artist_mix import GetArtistMix
from deezer_python_gql.generated.get_audiobook import GetAudiobook
from deezer_python_gql.generated.get_audiobook_chapter import GetAudiobookChapter
from deezer_python_gql.generated.get_banned_artists import GetBannedArtists
from deezer_python_gql.generated.get_banned_tracks import GetBannedTracks
from deezer_python_gql.generated.get_charts import GetCharts
from deezer_python_gql.generated.get_family import GetFamily
from deezer_python_gql.generated.get_favorite_albums import GetFavoriteAlbums
from deezer_python_gql.generated.get_favorite_albums_summary import GetFavoriteAlbumsSummary
from deezer_python_gql.generated.get_favorite_artists import GetFavoriteArtists
from deezer_python_gql.generated.get_favorite_artists_summary import GetFavoriteArtistsSummary
from deezer_python_gql.generated.get_favorite_audiobooks import GetFavoriteAudiobooks
from deezer_python_gql.generated.get_favorite_playlists import GetFavoritePlaylists
from deezer_python_gql.generated.get_favorite_podcasts import GetFavoritePodcasts
from deezer_python_gql.generated.get_favorite_tracks import GetFavoriteTracks
from deezer_python_gql.generated.get_favorite_tracks_summary import GetFavoriteTracksSummary
from deezer_python_gql.generated.get_flow import GetFlow
from deezer_python_gql.generated.get_flow_batch import GetFlowBatch
from deezer_python_gql.generated.get_flow_config_tracks import GetFlowConfigTracks
from deezer_python_gql.generated.get_flow_configs import GetFlowConfigs
from deezer_python_gql.generated.get_flow_tuner import GetFlowTuner
from deezer_python_gql.generated.get_infinite_track_mix import GetInfiniteTrackMix
from deezer_python_gql.generated.get_latest_podcast_episodes import GetLatestPodcastEpisodes
from deezer_python_gql.generated.get_livestream import GetLivestream
from deezer_python_gql.generated.get_made_for_me import GetMadeForMe
from deezer_python_gql.generated.get_me import GetMe
from deezer_python_gql.generated.get_music_together_affinity import (
    GetMusicTogetherAffinity,
)
from deezer_python_gql.generated.get_music_together_group import GetMusicTogetherGroup
from deezer_python_gql.generated.get_music_together_groups import GetMusicTogetherGroups
from deezer_python_gql.generated.get_personal_tracks import GetPersonalTracks
from deezer_python_gql.generated.get_playlist import GetPlaylist
from deezer_python_gql.generated.get_podcast import GetPodcast
from deezer_python_gql.generated.get_podcast_episode import GetPodcastEpisode
from deezer_python_gql.generated.get_podcast_episode_bookmarks import (
    GetPodcastEpisodeBookmarks,
)
from deezer_python_gql.generated.get_podcast_episodes_by_ids import (
    GetPodcastEpisodesByIds,
)
from deezer_python_gql.generated.get_recently_played import GetRecentlyPlayed
from deezer_python_gql.generated.get_recommendations import GetRecommendations
from deezer_python_gql.generated.get_similar_artists import GetSimilarArtists
from deezer_python_gql.generated.get_similar_tracks import GetSimilarTracks
from deezer_python_gql.generated.get_smart_tracklist import GetSmartTracklist
from deezer_python_gql.generated.get_track import GetTrack
from deezer_python_gql.generated.get_track_mix import GetTrackMix
from deezer_python_gql.generated.get_tracks_by_ids import GetTracksByIds
from deezer_python_gql.generated.get_user_charts import GetUserCharts
from deezer_python_gql.generated.get_user_playlists import GetUserPlaylists
from deezer_python_gql.generated.input_types import (
    PushQueueMediaInput,
    PushQueueStateClientDetailsInput,
    PushQueueStateInput,
)
from deezer_python_gql.generated.mark_as_not_played_podcast_episode import (
    MarkAsNotPlayedPodcastEpisode,
)
from deezer_python_gql.generated.mark_as_played_podcast_episode import (
    MarkAsPlayedPodcastEpisode,
)
from deezer_python_gql.generated.move_track_in_playlist import MoveTrackInPlaylist
from deezer_python_gql.generated.music_together_create_group import (
    MusicTogetherCreateGroup,
)
from deezer_python_gql.generated.music_together_generate_group_name import (
    MusicTogetherGenerateGroupName,
)
from deezer_python_gql.generated.music_together_join_group import MusicTogetherJoinGroup
from deezer_python_gql.generated.music_together_leave_group import MusicTogetherLeaveGroup
from deezer_python_gql.generated.push_queue_state import (
    PushQueueState,
    PushQueueStatePushQueueStatePushQueueStateError,
    PushQueueStatePushQueueStatePushQueueStateOutput,
)
from deezer_python_gql.generated.remove_album_from_favorite import RemoveAlbumFromFavorite
from deezer_python_gql.generated.remove_artist_from_favorite import RemoveArtistFromFavorite
from deezer_python_gql.generated.remove_audiobook_from_favorite import (
    RemoveAudiobookFromFavorite,
)
from deezer_python_gql.generated.remove_playlist_from_favorite import (
    RemovePlaylistFromFavorite,
)
from deezer_python_gql.generated.remove_podcast_from_favorite import (
    RemovePodcastFromFavorite,
)
from deezer_python_gql.generated.remove_track_from_favorite import RemoveTrackFromFavorite
from deezer_python_gql.generated.remove_tracks_from_playlist import RemoveTracksFromPlaylist
from deezer_python_gql.generated.search import Search
from deezer_python_gql.generated.search_flows import SearchFlows
from deezer_python_gql.generated.set_flow_discovery_tuner import SetFlowDiscoveryTuner
from deezer_python_gql.generated.unban_artist_from_recommendation import (
    UnbanArtistFromRecommendation,
)
from deezer_python_gql.generated.unban_track_from_recommendation import (
    UnbanTrackFromRecommendation,
)
from deezer_python_gql.generated.unbookmark_podcast_episode import UnbookmarkPodcastEpisode
from deezer_python_gql.generated.update_playlist import UpdatePlaylist

FIXTURES = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> dict[str, Any]:
    """Load a JSON fixture file and return its data dict."""
    with (FIXTURES / name).open() as f:
        result: dict[str, Any] = json.load(f)["data"]
    return result


def _make_jwt(
    exp: float | None = None, subject: str | None = None, user_id: str | None = None
) -> str:
    """
    Build a fake JWT with a configurable expiration timestamp.

    :param exp: Unix timestamp for JWT expiry. Defaults to 6 min from now.
    :param user_id: Optional ``userId`` claim, which Deezer sets to the account id.
    """
    if exp is None:
        exp = time.time() + 360  # 6 min, matching Deezer's real TTL
    header = base64.urlsafe_b64encode(b'{"alg":"ES256"}').rstrip(b"=").decode()
    payload_data: dict[str, float | str] = {"exp": exp}
    if subject is not None:
        payload_data["sub"] = subject
    if user_id is not None:
        payload_data["userId"] = user_id
    payload = base64.urlsafe_b64encode(json.dumps(payload_data).encode()).rstrip(b"=").decode()
    return f"{header}.{payload}.fake_signature"


def _mock_post_context_manager(response_body: bytes, status: int = 200) -> AsyncMock:
    """
    Create a mock aiohttp response async context manager.

    :param response_body: The raw bytes the response should return.
    :param status: HTTP status code (default 200).
    """
    mock_resp = AsyncMock()
    mock_resp.status = status
    mock_resp.ok = 200 <= status < 300
    mock_resp.read = AsyncMock(return_value=response_body)
    mock_resp.text = AsyncMock(return_value=response_body.decode())
    mock_resp.raise_for_status = MagicMock()
    mock_resp.cookies = SimpleCookie()

    cm = AsyncMock()
    cm.__aenter__ = AsyncMock(return_value=mock_resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _mock_auth_cm(jwt: str | None = None) -> AsyncMock:
    """Create a mock auth.deezer.com response context manager returning a JWT."""
    if jwt is None:
        jwt = _make_jwt()
    body = json.dumps({"jwt": jwt}).encode()
    return _mock_post_context_manager(body)


class _FakeCookieResponse:
    """Small aiohttp response stand-in for the shared-cookie regression test."""

    def __init__(
        self,
        body: bytes,
        response_cookies: SimpleCookie | None = None,
    ) -> None:
        self.status = 200
        self.ok = True
        self._body = body
        self.cookies = response_cookies or SimpleCookie()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def read(self) -> bytes:
        return self._body

    async def text(self) -> str:
        return self._body.decode()


class _FakeSharedSession:
    """Model Deezer preferring an existing refresh cookie over a new ARL."""

    def __init__(self) -> None:
        self.cookie_jar = CookieJar()
        self._arl_accounts = {"arl-a": "1001", "arl-b": "2002"}
        self._refresh_accounts = {"refresh-a": "1001", "refresh-b": "2002"}
        self._account_refresh = {value: key for key, value in self._refresh_accounts.items()}
        self._account_cookies = {
            account: {
                "refresh-token": refresh,
                "sid": f"sid-{account}",
                "dzr_uniq_id": f"unique-{account}",
                "_abck": f"abck-{account}",
                "bm_sz": f"bm-{account}",
            }
            for account, refresh in self._account_refresh.items()
        }
        self._account_jwt = {
            account: _make_jwt(subject=account) for account in self._arl_accounts.values()
        }
        self._jwt_account = {jwt: account for account, jwt in self._account_jwt.items()}
        self.requests: list[tuple[str, dict[str, str]]] = []

    def post(self, url: str, **kwargs: Any) -> _FakeCookieResponse:
        """Resolve the request identity and update the shared response-cookie jar."""
        request_cookies = {
            name: morsel.value for name, morsel in self.cookie_jar.filter_cookies(URL(url)).items()
        }
        request_cookies.update(kwargs.get("cookies") or {})
        self.requests.append((url, request_cookies))

        if url == DeezerBaseClient.AUTH_URL:
            if refresh := request_cookies.get("refresh-token"):
                account = self._refresh_accounts[refresh]
            else:
                account = self._arl_accounts[request_cookies["arl"]]
            response_cookies = SimpleCookie()
            for name, value in self._account_cookies[account].items():
                response_cookies[name] = value
                response_cookies[name]["domain"] = ".deezer.com"
                response_cookies[name]["path"] = "/"
            self.cookie_jar.update_cookies(response_cookies, response_url=URL(url))
            return _FakeCookieResponse(
                json.dumps({"jwt": self._account_jwt[account]}).encode(),
                response_cookies,
            )

        authorization = cast("dict[str, str]", kwargs["headers"])["Authorization"]
        jwt = authorization.removeprefix("Bearer ")
        account = self._jwt_account[jwt]
        return _FakeCookieResponse(json.dumps({"data": {"me": {"id": account}}}).encode())


# ---------------------------------------------------------------------------
# 1. Client setup
# ---------------------------------------------------------------------------


def test_client_import() -> None:
    """Verify the client class is importable from the top-level package."""
    assert DeezerGQLClient is not None


def test_client_instantiation() -> None:
    """Verify the client can be instantiated with an ARL."""
    client = DeezerGQLClient(arl="test_arl_value")
    assert client._arl == "test_arl_value"  # noqa: SLF001
    assert client.url == "https://pipe.deezer.com/api"


def test_client_has_generated_methods() -> None:
    """Verify that codegen produced all expected query methods."""
    client = DeezerGQLClient(arl="test")
    expected_methods = [
        "get_me",
        "get_track",
        "get_album",
        "get_artist",
        "get_playlist",
        "search",
        "get_flow",
        "get_flow_batch",
        "get_flow_configs",
        "get_flow_config_tracks",
        "get_made_for_me",
        "get_smart_tracklist",
        "get_charts",
        "get_recommendations",
        "get_recently_played",
        "get_favorite_artists",
        "get_favorite_albums",
        "get_favorite_tracks",
        "get_favorite_playlists",
        "get_livestream",
        "search_flows",
        "get_user_charts",
        "get_user_playlists",
        "get_personal_tracks",
        "add_artist_to_favorite",
        "remove_artist_from_favorite",
        "add_album_to_favorite",
        "remove_album_from_favorite",
        "add_track_to_favorite",
        "remove_track_from_favorite",
        "add_playlist_to_favorite",
        "remove_playlist_from_favorite",
        "ban_track_from_recommendation",
        "unban_track_from_recommendation",
        "ban_artist_from_recommendation",
        "unban_artist_from_recommendation",
        "create_playlist",
        "update_playlist",
        "delete_playlist",
        "add_tracks_to_playlist",
        "remove_tracks_from_playlist",
        "move_track_in_playlist",
        "get_podcast",
        "get_podcast_episode",
        "get_podcast_episodes_by_ids",
        "get_favorite_podcasts",
        "get_podcast_episode_bookmarks",
        "add_podcast_to_favorite",
        "remove_podcast_from_favorite",
        "bookmark_podcast_episode",
        "unbookmark_podcast_episode",
        "mark_as_played_podcast_episode",
        "mark_as_not_played_podcast_episode",
        "get_artist_mix",
        "get_track_mix",
        "get_similar_tracks",
        "get_similar_artists",
        "get_audiobook",
        "get_audiobook_chapter",
        "get_favorite_audiobooks",
        "get_favorite_tracks_summary",
        "get_favorite_albums_summary",
        "get_favorite_artists_summary",
        "add_audiobook_to_favorite",
        "remove_audiobook_from_favorite",
        "get_music_together_groups",
        "get_music_together_group",
        "get_music_together_affinity",
        "music_together_create_group",
        "music_together_join_group",
        "music_together_leave_group",
        "music_together_refresh_suggested_tracklist",
        "music_together_update_group_settings",
        "music_together_generate_group_name",
        "get_banned_artists",
        "get_banned_tracks",
        "get_flow_tuner",
        "get_infinite_track_mix",
        "get_latest_podcast_episodes",
        "get_tracks_by_ids",
        "set_flow_discovery_tuner",
        "push_queue_state",
    ]
    for method in expected_methods:
        assert hasattr(client, method), f"Missing method: {method}"
        assert callable(getattr(client, method))


# ---------------------------------------------------------------------------
# 2. Lifecycle (connection pool management)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_close_shuts_down_internal_session() -> None:
    """Verify close() calls close() on the internally-created aiohttp session."""
    client = DeezerBaseClient(arl="test")

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = AsyncMock()
        mock_cls.return_value = mock_instance

        # Trigger lazy creation
        client._get_session()  # noqa: SLF001
        assert client._session is mock_instance  # noqa: SLF001

        await client.close()

    mock_instance.close.assert_awaited_once()
    assert client._session is None  # noqa: SLF001


@pytest.mark.asyncio
async def test_close_skips_external_session() -> None:
    """Verify close() does NOT close an externally-provided session."""
    external = AsyncMock()
    client = DeezerBaseClient(arl="test", session=external)

    await client.close()

    external.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_context_manager_calls_close() -> None:
    """Verify the async context manager closes the client on exit."""
    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = AsyncMock()
        mock_cls.return_value = mock_instance

        async with DeezerBaseClient(arl="test") as client:
            client._get_session()  # noqa: SLF001

    mock_instance.close.assert_awaited_once()


# ---------------------------------------------------------------------------
# 3. Auth flow (mocked HTTP)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auth_acquires_jwt_on_first_request() -> None:
    """Verify the client fetches a JWT via ARL on the first execute() call."""
    jwt = _make_jwt()
    client = DeezerBaseClient(arl="test_arl")

    auth_cm = _mock_auth_cm(jwt)
    gql_cm = _mock_post_context_manager(
        json.dumps({"data": {"me": {"id": "1"}}}).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(side_effect=[auth_cm, gql_cm])
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        resp = await client.execute(query="{ me { id } }")

    assert resp.status == 200
    assert client._jwt == jwt  # noqa: SLF001


@pytest.mark.asyncio
async def test_auth_reuses_valid_jwt() -> None:
    """Verify the client does NOT re-auth when the JWT is still valid."""
    client = DeezerBaseClient(arl="test_arl")
    # Pre-seed a valid JWT (expires far in the future)
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    gql_cm = _mock_post_context_manager(
        json.dumps({"data": {"me": {"id": "1"}}}).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.execute(query="{ me { id } }")

        # Only 1 call (the GQL query), no auth call
        assert mock_instance.post.call_count == 1


@pytest.mark.asyncio
async def test_auth_refreshes_expiring_jwt() -> None:
    """Verify the client refreshes when JWT is within the 30s margin."""
    client = DeezerBaseClient(arl="test_arl")
    # Pre-seed a JWT that expires in 10 seconds (within 30s margin)
    client._jwt = _make_jwt(exp=time.time() + 10)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 10  # noqa: SLF001

    new_jwt = _make_jwt(exp=time.time() + 600)
    auth_cm = _mock_auth_cm(new_jwt)
    gql_cm = _mock_post_context_manager(
        json.dumps({"data": {"me": {"id": "1"}}}).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(side_effect=[auth_cm, gql_cm])
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.execute(query="{ me { id } }")

    assert client._jwt == new_jwt  # noqa: SLF001


@pytest.mark.asyncio
async def test_auth_sends_arl_cookie_to_correct_domain() -> None:
    """Verify the ARL cookie is sent to auth.deezer.com, not www.deezer.com."""
    client = DeezerBaseClient(arl="my_secret_arl")

    auth_cm = _mock_auth_cm()
    gql_cm = _mock_post_context_manager(
        json.dumps({"data": {"me": {"id": "1"}}}).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(side_effect=[auth_cm, gql_cm])
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.execute(query="{ me { id } }")

    # First call was the auth request
    auth_call = mock_instance.post.call_args_list[0]
    assert auth_call.args[0] == "https://auth.deezer.com/login/arl"
    assert auth_call.kwargs["cookies"] == {"arl": "my_secret_arl"}


@pytest.mark.asyncio
async def test_auth_family_profile_signs_in_with_account_id() -> None:
    """Verify a Family profile sends the admin's ARL and its id in the payload."""
    client = DeezerBaseClient(arl="admin_arl", account_id="456")

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=_mock_auth_cm(_make_jwt(user_id="456")))
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client._ensure_jwt()  # noqa: SLF001

    auth_call = mock_instance.post.call_args
    assert auth_call.kwargs["params"]["i"] == "p"
    assert auth_call.kwargs["json"] == {"arl": "admin_arl", "account_id": "456"}


@pytest.mark.asyncio
async def test_auth_family_profile_rejects_a_token_for_another_account() -> None:
    """Verify a token for another account is never used for a Family profile."""
    client = DeezerBaseClient(arl="admin_arl", account_id="456")

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=_mock_auth_cm(_make_jwt(user_id="123")))
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientAuthError, match="Family profile 456"):
            await client._ensure_jwt()  # noqa: SLF001


@pytest.mark.parametrize(("first_arl", "second_arl"), [("arl-a", "arl-b"), ("arl-b", "arl-a")])
@pytest.mark.asyncio
async def test_shared_session_keeps_account_cookies_isolated(
    first_arl: str, second_arl: str
) -> None:
    """Verify a shared jar cannot make the first authenticated account win."""
    session = _FakeSharedSession()
    expected = session._arl_accounts  # noqa: SLF001
    first = DeezerGQLClient(arl=first_arl, session=cast("ClientSession", session))
    second = DeezerGQLClient(arl=second_arl, session=cast("ClientSession", session))

    first_me = await first.get_me()
    second_me = await second.get_me()

    assert first_me is not None
    assert second_me is not None
    assert first_me.id == expected[first_arl]
    assert second_me.id == expected[second_arl]

    auth_requests = [cookies for url, cookies in session.requests if url == first.AUTH_URL]
    pipe_requests = [cookies for url, cookies in session.requests if url == first.url]
    assert auth_requests == [
        {"arl": first_arl},
        {
            **dict.fromkeys(session._account_cookies[first_me.id], ""),  # noqa: SLF001
            "arl": second_arl,
        },
    ]
    assert pipe_requests == [
        session._account_cookies[first_me.id],  # noqa: SLF001
        session._account_cookies[second_me.id],  # noqa: SLF001
    ]


@pytest.mark.asyncio
async def test_auth_parses_text_plain_response() -> None:
    """Verify the client handles auth.deezer.com's text/plain JSON response."""
    jwt = _make_jwt()
    client = DeezerBaseClient(arl="test")

    auth_cm = _mock_auth_cm(jwt)

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        result = await client._ensure_jwt()  # noqa: SLF001

    assert result == jwt
    assert client._jwt_expires_at > 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_auth_rejected_arl_raises_auth_error() -> None:
    """Verify a 4xx from auth.deezer.com raises GraphQLClientAuthError."""
    client = DeezerBaseClient(arl="bad_arl")
    auth_cm = _mock_post_context_manager(b"Forbidden", status=403)

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientAuthError, match="HTTP 403"):
            await client._ensure_jwt()  # noqa: SLF001


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 503])
async def test_auth_server_error_raises_http_error(status: int) -> None:
    """Verify a 5xx or 429 from auth.deezer.com raises GraphQLClientHttpError, not AuthError."""
    client = DeezerBaseClient(arl="test_arl")
    auth_cm = _mock_post_context_manager(b"Service Unavailable", status=status)

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientHttpError) as exc_info:
            await client._ensure_jwt()  # noqa: SLF001
    assert exc_info.value.status_code == status


@pytest.mark.asyncio
async def test_auth_invalid_json_raises_auth_error() -> None:
    """Verify a non-JSON auth response raises GraphQLClientAuthError."""
    client = DeezerBaseClient(arl="test_arl")
    auth_cm = _mock_post_context_manager(b"<html>maintenance</html>")

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientAuthError):
            await client._ensure_jwt()  # noqa: SLF001


@pytest.mark.asyncio
async def test_auth_missing_jwt_key_raises_auth_error() -> None:
    """Verify an auth response without a 'jwt' key raises GraphQLClientAuthError."""
    client = DeezerBaseClient(arl="test_arl")
    auth_cm = _mock_post_context_manager(json.dumps({"error": "invalid arl"}).encode())

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientAuthError):
            await client._ensure_jwt()  # noqa: SLF001


@pytest.mark.asyncio
async def test_auth_concurrent_refresh_single_auth_call() -> None:
    """Verify concurrent expired-JWT requests trigger exactly one auth call."""
    client = DeezerBaseClient(arl="test_arl")
    auth_cm = _mock_auth_cm()

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=auth_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        results = await asyncio.gather(
            client._ensure_jwt(),  # noqa: SLF001
            client._ensure_jwt(),  # noqa: SLF001
            client._ensure_jwt(),  # noqa: SLF001
        )

    assert mock_instance.post.call_count == 1
    assert len(set(results)) == 1


@pytest.mark.asyncio
async def test_execute_sets_default_timeout() -> None:
    """Verify execute() applies the 30s default request timeout."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    gql_cm = _mock_post_context_manager(json.dumps({"data": {"me": {"id": "1"}}}).encode())

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.execute(query="{ me { id } }")

    timeout = mock_instance.post.call_args.kwargs["timeout"]
    assert timeout.total == DeezerBaseClient.REQUEST_TIMEOUT_SECONDS


# ---------------------------------------------------------------------------
# 4. Error handling (mocked HTTP)
# ---------------------------------------------------------------------------


def test_get_data_raises_on_http_error() -> None:
    """Verify get_data raises GraphQLClientHttpError for non-2xx responses."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=500,
        data=b"Internal Server Error",
        is_success=False,
    )

    with pytest.raises(GraphQLClientHttpError) as exc_info:
        client.get_data(response)
    assert exc_info.value.status_code == 500


def test_get_data_raises_on_invalid_json() -> None:
    """Verify get_data raises GraphQLClientInvalidResponseError for malformed JSON."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=b"this is not json",
        is_success=True,
    )

    with pytest.raises(GraphQLClientInvalidResponseError):
        client.get_data(response)


def test_get_data_raises_on_missing_data_key() -> None:
    """Verify get_data raises when response JSON has neither 'data' nor 'errors'."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=json.dumps({"something": "unexpected"}).encode(),
        is_success=True,
    )

    with pytest.raises(GraphQLClientInvalidResponseError):
        client.get_data(response)


def test_get_data_logs_partial_errors_at_debug(caplog: pytest.LogCaptureFixture) -> None:
    """Verify items Deezer no longer has are logged at debug level, not as a warning."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=json.dumps(
            {
                "data": {"me": {"id": "1"}},
                "errors": [{"message": "PodcastEpisode does not exist", "path": ["me"]}],
            }
        ).encode(),
        is_success=True,
    )

    with caplog.at_level(logging.DEBUG, logger="deezer_python_gql"):
        assert client.get_data(response) == {"me": {"id": "1"}}
    assert [record.levelno for record in caplog.records] == [logging.DEBUG]


def test_get_data_raises_on_graphql_errors() -> None:
    """Verify get_data raises GraphQLClientGraphQLMultiError for GraphQL-level errors."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=json.dumps(
            {
                "data": None,
                "errors": [
                    {"message": "Track not found", "locations": [{"line": 1, "column": 1}]},
                    {"message": "Unauthorized"},
                ],
            }
        ).encode(),
        is_success=True,
    )

    with pytest.raises(GraphQLClientGraphQLMultiError) as exc_info:
        client.get_data(response)
    assert len(exc_info.value.errors) == 2
    assert exc_info.value.errors[0].message == "Track not found"
    assert exc_info.value.errors[1].message == "Unauthorized"


def test_get_data_returns_data_on_success() -> None:
    """Verify get_data returns the 'data' dict on a normal response."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=json.dumps({"data": {"track": {"id": "123", "title": "Test"}}}).encode(),
        is_success=True,
    )

    data = client.get_data(response)
    assert data == {"track": {"id": "123", "title": "Test"}}


# ---------------------------------------------------------------------------
# 5. check_audiobook_ids tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_check_audiobook_ids_returns_matching() -> None:
    """Verify check_audiobook_ids returns IDs that are valid audiobooks."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    # a0 is an audiobook (has displayTitle), a1 is not (displayTitle is null)
    gql_cm = _mock_post_context_manager(
        json.dumps(
            {
                "data": {
                    "a0": {"id": "111", "displayTitle": "Test Book"},
                    "a1": {"id": "222", "displayTitle": None},
                }
            }
        ).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        result = await client.check_audiobook_ids(["111", "222"])

    assert result == {"111"}


@pytest.mark.asyncio
async def test_check_audiobook_ids_empty_input() -> None:
    """Verify check_audiobook_ids returns empty set for empty input."""
    client = DeezerBaseClient(arl="test_arl")
    result = await client.check_audiobook_ids([])
    assert result == set()


@pytest.mark.asyncio
async def test_check_audiobook_ids_chunks_large_input() -> None:
    """Verify large ID lists are split into multiple aliased queries."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    chunk_size = DeezerBaseClient.AUDIOBOOK_CHECK_CHUNK_SIZE
    album_ids = [str(n) for n in range(chunk_size * 2 + 10)]

    def _chunk_response(size: int) -> AsyncMock:
        data = {f"a{i}": {"id": "x", "displayTitle": "Book"} for i in range(size)}
        return _mock_post_context_manager(json.dumps({"data": data}).encode())

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(
            side_effect=[
                _chunk_response(chunk_size),
                _chunk_response(chunk_size),
                _chunk_response(10),
            ]
        )
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        result = await client.check_audiobook_ids(album_ids)

    assert mock_instance.post.call_count == 3
    assert result == set(album_ids)


@pytest.mark.asyncio
async def test_check_audiobook_ids_escapes_ids() -> None:
    """Verify IDs are JSON-escaped and cannot break out of the query string."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    gql_cm = _mock_post_context_manager(json.dumps({"data": {"a0": None}}).encode())

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.check_audiobook_ids(['123") { id } evil: me { id'])

    query = mock_instance.post.call_args.kwargs["json"]["query"]
    assert 'audiobookId: "123\\") { id } evil: me { id"' in query


@pytest.mark.asyncio
async def test_check_audiobook_ids_swallows_alias_scoped_errors() -> None:
    """Verify per-alias not-found errors yield an empty set (none are audiobooks)."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    gql_cm = _mock_post_context_manager(
        json.dumps(
            {
                "data": None,
                "errors": [
                    {"message": "Audiobook not found", "path": ["a0"]},
                    {"message": "Audiobook not found", "path": ["a1"]},
                ],
            }
        ).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        result = await client.check_audiobook_ids(["111", "222"])

    assert result == set()


@pytest.mark.asyncio
async def test_check_audiobook_ids_raises_on_query_level_errors() -> None:
    """Verify non-alias errors (e.g. complexity limit) surface instead of being swallowed."""
    client = DeezerBaseClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001

    gql_cm = _mock_post_context_manager(
        json.dumps(
            {
                "data": None,
                "errors": [{"message": "Query complexity limit exceeded"}],
            }
        ).encode(),
    )

    with patch("deezer_python_gql.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        with pytest.raises(GraphQLClientGraphQLMultiError):
            await client.check_audiobook_ids(["111", "222"])


def test_get_data_error_uses_response_operation_name() -> None:
    """Verify GraphQL errors are attributed to the operation carried by the response."""
    client = DeezerBaseClient(arl="test")
    response = GQLResponse(
        status=200,
        data=json.dumps({"data": None, "errors": [{"message": "boom"}]}).encode(),
        is_success=True,
        operation_name="GetTrack",
    )

    with pytest.raises(GraphQLClientGraphQLMultiError) as exc_info:
        client.get_data(response)
    assert exc_info.value.operation_name == "GetTrack"


# ---------------------------------------------------------------------------
# 6. Model smoke tests (one per query — fixture-based)
# ---------------------------------------------------------------------------


def test_smoke_get_me() -> None:
    """Verify GetMe fixture parses and the user ID is accessible."""
    data = _load_fixture("get_me.json")
    result = GetMe.model_validate(data)
    assert result.me is not None
    assert result.me.id == "1234567890"


def test_smoke_get_track() -> None:
    """Verify GetTrack fixture parses with nested album, contributors, and media."""
    data = _load_fixture("get_track.json")
    track = GetTrack.model_validate(data).track
    assert track is not None
    assert track.id == "3135556"
    assert track.title == "Harder, Better, Faster, Stronger"
    assert track.duration == 226
    assert track.gain == -8.2
    assert track.is_banned_from_recommendation is False
    # Nested structures
    assert track.album is not None
    assert track.album.id == "302127"
    assert len(track.contributors.edges) > 0
    assert track.media is not None
    assert track.media.token.payload  # non-empty token
    assert track.media.estimated_sizes.flac_24 is None


def test_smoke_get_album() -> None:
    """Verify GetAlbum fixture parses with cover, contributors, and paginated tracks."""
    data = _load_fixture("get_album.json")
    album = GetAlbum.model_validate(data).album
    assert album is not None
    assert album.id == "302127"
    assert album.display_title == "Discovery"
    assert album.tracks_count > 0
    assert album.subtypes.is_studio is True
    assert album.subtypes.is_live is False
    assert len(album.tracks.edges) > 0
    assert len(album.contributors.edges) > 0


def test_smoke_get_artist() -> None:
    """Verify GetArtist fixture parses with picture, top tracks, and albums."""
    data = _load_fixture("get_artist.json")
    artist = GetArtist.model_validate(data).artist
    assert artist is not None
    assert artist.id == "27"
    assert artist.name == "Daft Punk"
    assert artist.fans_count > 0
    assert artist.is_banned_from_recommendation is False
    assert artist.social.website == "https://example.com"
    assert artist.hero_picture is not None
    assert artist.hero_picture.urls[0].endswith("1920x1080-000000-80-0-0.jpg")
    assert artist.top_tracks is not None
    assert len(artist.top_tracks.edges) > 0
    assert len(artist.albums.edges) > 0


def test_smoke_get_playlist() -> None:
    """Verify GetPlaylist fixture parses with owner, paginated tracks and add dates."""
    data = _load_fixture("get_playlist.json")
    playlist = GetPlaylist.model_validate(data).playlist
    assert playlist is not None
    assert playlist.id == "53362031"
    assert playlist.title
    assert playlist.owner is not None
    assert playlist.last_modification_date == "2026-01-15T10:00:00.000Z"
    assert len(playlist.tracks.edges) > 0
    assert playlist.tracks.edges[0].added_at == "2026-09-18T07:30:12.000Z"


def test_smoke_search() -> None:
    """Verify Search fixture parses all result types with pagination info."""
    data = _load_fixture("search.json")
    search = Search.model_validate(data).search
    assert search is not None
    results = search.results
    assert len(results.tracks.edges) > 0
    assert len(results.albums.edges) > 0
    assert len(results.artists.edges) > 0
    assert len(results.playlists.edges) > 0
    assert len(results.livestreams.edges) > 0
    assert results.livestreams.edges[0].node is not None
    assert results.livestreams.edges[0].node.name == "Deezer Pop"
    assert isinstance(results.tracks.page_info.has_next_page, bool)


# ---------------------------------------------------------------------------
# 6. Browse-related model smoke tests (new queries)
# ---------------------------------------------------------------------------


def test_smoke_get_flow() -> None:
    """Verify GetFlow fixture parses with flow tracks."""
    data = _load_fixture("get_flow.json")
    me = GetFlow.model_validate(data).me
    assert me is not None
    assert me.flow is not None
    assert me.flow.id == "flow:default"
    assert me.flow.title == "Flow"
    assert len(me.flow.tracks) == 2
    assert me.flow.tracks[0].track is not None
    assert me.flow.tracks[0].track.title == "Harder, Better, Faster, Stronger"


def test_smoke_get_flow_batch() -> None:
    """Verify GetFlowBatch fixture parses 4 aliased track batches."""
    data = _load_fixture("get_flow_batch.json")
    me = GetFlowBatch.model_validate(data).me
    assert me is not None
    flow = me.flow
    assert flow is not None
    assert flow.id == "flow:default"
    assert len(flow.batch_1) == 1
    assert len(flow.batch_2) == 1
    assert len(flow.batch_3) == 1
    assert len(flow.batch_4) == 1
    assert flow.batch_1[0].track is not None
    assert flow.batch_1[0].track.title == "Batch One Track"
    assert flow.batch_2[0].track is not None
    assert flow.batch_2[0].track.title == "Batch Two Track"
    assert flow.batch_3[0].track is not None
    assert flow.batch_3[0].track.is_explicit is True
    assert flow.batch_4[0].track is not None
    assert flow.batch_4[0].track.id == "401"


def test_smoke_get_flow_configs() -> None:
    """Verify GetFlowConfigs fixture parses mood and genre flow configs."""
    data = _load_fixture("get_flow_configs.json")
    me = GetFlowConfigs.model_validate(data).me
    assert me is not None
    configs = me.flow_configs
    assert len(configs.moods.edges) == 3
    assert len(configs.genres.edges) == 3
    mood_node = configs.moods.edges[0].node
    assert mood_node is not None
    assert mood_node.title == "Chill"
    genre_node = configs.genres.edges[0].node
    assert genre_node is not None
    assert genre_node.title == "Rock"
    assert configs.moods.page_info.has_next_page is True


def test_smoke_get_flow_config_tracks() -> None:
    """Verify GetFlowConfigTracks fixture parses tracks for a flow config."""
    data = _load_fixture("get_flow_config_tracks.json")
    flow_config = GetFlowConfigTracks.model_validate(data).flow_config
    assert flow_config is not None
    assert flow_config.id == "flow_config:chill"
    assert flow_config.title == "Chill"
    assert len(flow_config.tracks) == 1
    assert flow_config.tracks[0].track is not None
    assert flow_config.tracks[0].track.title == "Around the World"


def test_smoke_get_made_for_me() -> None:
    """Verify GetMadeForMe fixture parses SmartTracklist and Flow items."""
    data = _load_fixture("get_made_for_me.json")
    me = GetMadeForMe.model_validate(data).me
    assert me is not None
    edges = me.made_for_me.edges
    assert len(edges) == 3
    # First two are SmartTracklists, third is a Flow
    node_0 = edges[0].node
    assert node_0 is not None
    assert node_0.typename__ == "SmartTracklist"
    assert node_0.expires_at == "2026-01-16T03:00:00.000Z"
    node_2 = edges[2].node
    assert node_2 is not None
    assert node_2.typename__ == "Flow"


def test_smoke_get_smart_tracklist() -> None:
    """Verify GetSmartTracklist fixture parses with paginated tracks."""
    data = _load_fixture("get_smart_tracklist.json")
    st = GetSmartTracklist.model_validate(data).smart_tracklist
    assert st is not None
    assert st.id == "smart:daily_mix_1"
    assert st.title == "Your Daily Mix 1"
    assert st.expires_at == "2026-01-16T03:00:00.000Z"
    assert len(st.tracks.edges) == 2
    track_node = st.tracks.edges[0].node
    assert track_node is not None
    assert track_node.title == "Harder, Better, Faster, Stronger"
    assert st.tracks.page_info.has_next_page is True


def test_smoke_get_charts() -> None:
    """Verify GetCharts fixture parses all chart categories."""
    data = _load_fixture("get_charts.json")
    charts = GetCharts.model_validate(data).charts
    assert charts is not None
    country = charts.country
    assert country is not None
    assert country.tracks is not None
    assert country.albums is not None
    assert country.artists is not None
    assert country.playlists is not None
    assert len(country.tracks.edges) > 0
    assert len(country.albums.edges) > 0
    assert len(country.artists.edges) > 0
    assert len(country.playlists.edges) > 0
    first_track = country.tracks.edges[0].node
    assert first_track is not None
    assert first_track.title == "Greedy"


def test_smoke_get_recommendations() -> None:
    """Verify GetRecommendations fixture parses all recommendation categories."""
    data = _load_fixture("get_recommendations.json")
    me = GetRecommendations.model_validate(data).me
    assert me is not None
    reco = me.recommendations
    assert len(reco.playlists.edges) > 0
    assert len(reco.artist_playlists.edges) == 2
    assert reco.artist_playlists.edges[0].node is not None
    assert reco.artist_playlists.edges[0].node.title == "This Is Daft Punk"
    assert len(reco.new_releases.edges) > 0
    assert len(reco.artists.edges) > 0
    assert reco.hot_tracks is not None
    assert len(reco.hot_tracks) > 0
    assert reco.hot_tracks[0].title == "Harder, Better, Faster, Stronger"


def test_smoke_get_recently_played() -> None:
    """Verify GetRecentlyPlayed fixture parses mixed content types."""
    data = _load_fixture("get_recently_played.json")
    me = GetRecentlyPlayed.model_validate(data).me
    assert me is not None
    edges = me.recently_played.edges
    assert len(edges) == 5
    # Check discriminated union types
    node_0 = edges[0].node
    assert node_0 is not None
    assert node_0.typename__ == "Album"
    node_1 = edges[1].node
    assert node_1 is not None
    assert node_1.typename__ == "Playlist"
    node_2 = edges[2].node
    assert node_2 is not None
    assert node_2.typename__ == "Artist"
    node_3 = edges[3].node
    assert node_3 is not None
    assert node_3.typename__ == "Flow"
    node_4 = edges[4].node
    assert node_4 is not None
    assert node_4.typename__ == "SmartTracklist"


def test_smoke_get_favorite_artists() -> None:
    """Verify GetFavoriteArtists fixture parses with pagination."""
    data = _load_fixture("get_favorite_artists.json")
    me = GetFavoriteArtists.model_validate(data).me
    assert me is not None
    artists = me.user_favorites.artists
    assert artists is not None
    assert len(artists.edges) == 2
    artist_node = artists.edges[0].node
    assert artist_node is not None
    assert artist_node.name == "Daft Punk"
    assert [edge.node.id for edge in artist_node.albums.edges if edge.node] == ["302127", "6575789"]
    assert artists.edges[0].favorited_at == "2025-06-15"
    assert artists.page_info.has_next_page is True


def test_smoke_get_favorite_albums() -> None:
    """Verify GetFavoriteAlbums fixture parses with pagination."""
    data = _load_fixture("get_favorite_albums.json")
    me = GetFavoriteAlbums.model_validate(data).me
    assert me is not None
    albums = me.user_favorites.albums
    assert albums is not None
    assert len(albums.edges) == 1
    album_node = albums.edges[0].node
    assert album_node is not None
    assert album_node.display_title == "Discovery"
    assert albums.edges[0].favorited_at == "2025-06-15"
    assert albums.page_info.has_next_page is True


def test_smoke_get_favorite_tracks() -> None:
    """Verify GetFavoriteTracks fixture parses with pagination."""
    data = _load_fixture("get_favorite_tracks.json")
    me = GetFavoriteTracks.model_validate(data).me
    assert me is not None
    tracks = me.user_favorites.tracks
    assert tracks is not None
    assert len(tracks.edges) == 1
    track_node = tracks.edges[0].node
    assert track_node is not None
    assert track_node.title == "Harder, Better, Faster, Stronger"
    assert tracks.edges[0].favorited_at == "2025-06-15"
    assert tracks.page_info.has_next_page is True


def test_date_scalar_rejects_non_strings() -> None:
    """Date scalar fields are typed as ISO 8601 strings, so other values fail validation."""
    data = _load_fixture("get_favorite_tracks.json")
    data["me"]["userFavorites"]["tracks"]["edges"][0]["favoritedAt"] = 1749945600
    with pytest.raises(ValidationError, match="favoritedAt"):
        GetFavoriteTracks.model_validate(data)


def test_smoke_get_favorite_playlists() -> None:
    """Verify GetFavoritePlaylists fixture parses with pagination."""
    data = _load_fixture("get_favorite_playlists.json")
    me = GetFavoritePlaylists.model_validate(data).me
    assert me is not None
    playlists = me.user_favorites.playlists
    assert playlists is not None
    assert len(playlists.edges) == 1
    playlist_node = playlists.edges[0].node
    assert playlist_node is not None
    assert playlist_node.title == "Electronic Hits"
    assert playlists.edges[0].favorited_at == "2025-06-15"
    assert playlists.page_info.has_next_page is True


def test_smoke_search_flows() -> None:
    """Verify SearchFlows fixture parses with flow config nodes."""
    data = _load_fixture("search_flows.json")
    search = SearchFlows.model_validate(data).search
    assert search is not None
    flow_configs = search.results.flow_configs
    assert len(flow_configs.edges) == 5
    first_node = flow_configs.edges[0].node
    assert first_node is not None
    assert first_node.id == "flow_config:chill"
    assert first_node.title == "Chill"
    assert first_node.visuals.hardware_square_icon is not None
    assert len(first_node.visuals.hardware_square_icon.urls) == 1
    assert flow_configs.page_info.has_next_page is True


def test_smoke_get_user_charts() -> None:
    """Verify GetUserCharts fixture parses personal top tracks, artists, and albums."""
    data = _load_fixture("get_user_charts.json")
    me = GetUserCharts.model_validate(data).me
    assert me is not None
    charts = me.charts
    assert charts is not None
    assert charts.tracks is not None
    assert len(charts.tracks.edges) > 0
    assert charts.artists is not None
    assert len(charts.artists.edges) > 0
    assert charts.albums is not None
    assert len(charts.albums.edges) > 0


# ---------------------------------------------------------------------------
# 6. User playlists query smoke test
# ---------------------------------------------------------------------------


def test_smoke_get_user_playlists() -> None:
    """Verify GetUserPlaylists fixture parses with paginated playlist nodes."""
    data = _load_fixture("get_user_playlists.json")
    me = GetUserPlaylists.model_validate(data).me
    assert me is not None
    playlists = me.playlists
    assert len(playlists.edges) == 1
    node = playlists.edges[0].node
    assert node is not None
    assert node.id == "1000000001"
    assert node.title == "My Playlist"
    assert node.estimated_tracks_count == 42
    assert node.owner is not None
    assert node.owner.name == "TestUser"
    assert playlists.page_info.has_next_page is False


# ---------------------------------------------------------------------------
# 6b. Personal tracks query smoke test
# ---------------------------------------------------------------------------


def test_smoke_get_personal_tracks() -> None:
    """Verify GetPersonalTracks fixture parses with paginated track nodes."""
    data = _load_fixture("get_personal_tracks.json")
    me = GetPersonalTracks.model_validate(data).me
    assert me is not None
    tracks = me.personal_tracks
    assert len(tracks.edges) == 2
    node = tracks.edges[0].node
    assert node is not None
    assert node.id == "9000001"
    assert node.title == "My Recording"
    assert node.duration == 245
    assert tracks.page_info.has_next_page is False


# ---------------------------------------------------------------------------
# 7. Favorite mutation smoke tests
# ---------------------------------------------------------------------------


def test_smoke_add_artist_to_favorite() -> None:
    """Verify AddArtistToFavorite fixture parses with returned artist."""
    data = _load_fixture("add_artist_to_favorite.json")
    result = AddArtistToFavorite.model_validate(data)
    assert result.add_artist_to_favorite.artist.id == "100000001"
    assert result.add_artist_to_favorite.artist.name == "Test Artist"


def test_smoke_remove_artist_from_favorite() -> None:
    """Verify RemoveArtistFromFavorite fixture parses with returned artist."""
    data = _load_fixture("remove_artist_from_favorite.json")
    result = RemoveArtistFromFavorite.model_validate(data)
    assert result.remove_artist_from_favorite.artist.id == "100000001"
    assert result.remove_artist_from_favorite.artist.name == "Test Artist"


def test_smoke_add_album_to_favorite() -> None:
    """Verify AddAlbumToFavorite fixture parses with returned album."""
    data = _load_fixture("add_album_to_favorite.json")
    result = AddAlbumToFavorite.model_validate(data)
    assert result.add_album_to_favorite.album.id == "100000001"
    assert result.add_album_to_favorite.album.display_title == "Test Album"


def test_smoke_remove_album_from_favorite() -> None:
    """Verify RemoveAlbumFromFavorite fixture parses with returned album."""
    data = _load_fixture("remove_album_from_favorite.json")
    result = RemoveAlbumFromFavorite.model_validate(data)
    assert result.remove_album_from_favorite.album.id == "100000001"
    assert result.remove_album_from_favorite.album.display_title == "Test Album"


def test_smoke_add_track_to_favorite() -> None:
    """Verify AddTrackToFavorite fixture parses with returned track."""
    data = _load_fixture("add_track_to_favorite.json")
    result = AddTrackToFavorite.model_validate(data)
    assert result.add_track_to_favorite.track.id == "100000001"
    assert result.add_track_to_favorite.track.title == "Test Track"


def test_smoke_remove_track_from_favorite() -> None:
    """Verify RemoveTrackFromFavorite fixture parses with returned track."""
    data = _load_fixture("remove_track_from_favorite.json")
    result = RemoveTrackFromFavorite.model_validate(data)
    assert result.remove_track_from_favorite.track.id == "100000001"
    assert result.remove_track_from_favorite.track.title == "Test Track"


def test_smoke_add_playlist_to_favorite() -> None:
    """Verify AddPlaylistToFavorite fixture parses with returned playlist."""
    data = _load_fixture("add_playlist_to_favorite.json")
    result = AddPlaylistToFavorite.model_validate(data)
    assert result.add_playlist_to_favorite.playlist.id == "1000000001"
    assert result.add_playlist_to_favorite.playlist.title == "Test Playlist"


def test_smoke_remove_playlist_from_favorite() -> None:
    """Verify RemovePlaylistFromFavorite fixture parses with returned playlist."""
    data = _load_fixture("remove_playlist_from_favorite.json")
    result = RemovePlaylistFromFavorite.model_validate(data)
    assert result.remove_playlist_from_favorite.playlist.id == "1000000001"
    assert result.remove_playlist_from_favorite.playlist.title == "Test Playlist"


def test_smoke_ban_track_from_recommendation() -> None:
    """Verify BanTrackFromRecommendation fixture parses with status and returned track."""
    data = _load_fixture("ban_track_from_recommendation.json")
    result = BanTrackFromRecommendation.model_validate(data)
    assert result.ban_track_from_recommendation.status is True
    assert result.ban_track_from_recommendation.track.id == "100000001"
    assert result.ban_track_from_recommendation.track.title == "Test Track"


def test_smoke_ban_artist_from_recommendation() -> None:
    """Verify BanArtistFromRecommendation fixture parses with status and returned artist."""
    data = _load_fixture("ban_artist_from_recommendation.json")
    result = BanArtistFromRecommendation.model_validate(data)
    assert result.ban_artist_from_recommendation.status is True
    assert result.ban_artist_from_recommendation.artist.id == "100000001"
    assert result.ban_artist_from_recommendation.artist.name == "Test Artist"


def test_smoke_unban_track_from_recommendation() -> None:
    """Verify UnbanTrackFromRecommendation fixture parses with status and returned track."""
    data = _load_fixture("unban_track_from_recommendation.json")
    result = UnbanTrackFromRecommendation.model_validate(data)
    assert result.unban_track_from_recommendation.status is True
    assert result.unban_track_from_recommendation.track.id == "100000001"
    assert result.unban_track_from_recommendation.track.title == "Test Track"


def test_smoke_unban_artist_from_recommendation() -> None:
    """Verify UnbanArtistFromRecommendation fixture parses with status and returned artist."""
    data = _load_fixture("unban_artist_from_recommendation.json")
    result = UnbanArtistFromRecommendation.model_validate(data)
    assert result.unban_artist_from_recommendation.status is True
    assert result.unban_artist_from_recommendation.artist.id == "100000001"
    assert result.unban_artist_from_recommendation.artist.name == "Test Artist"


# ---------------------------------------------------------------------------
# 8. Playlist mutation smoke tests
# ---------------------------------------------------------------------------


def test_smoke_create_playlist() -> None:
    """Verify CreatePlaylist fixture parses with returned playlist."""
    data = _load_fixture("create_playlist.json")
    result = CreatePlaylist.model_validate(data)
    playlist = result.create_playlist.playlist
    assert playlist is not None
    assert playlist.id == "1000000001"
    assert playlist.title == "New Playlist"


def test_smoke_update_playlist() -> None:
    """Verify UpdatePlaylist fixture parses with returned playlist."""
    data = _load_fixture("update_playlist.json")
    result = UpdatePlaylist.model_validate(data)
    playlist = result.update_playlist.playlist
    assert playlist is not None
    assert playlist.id == "1000000001"
    assert playlist.title == "Updated Playlist"


def test_smoke_delete_playlist() -> None:
    """Verify DeletePlaylist fixture parses with delete status."""
    data = _load_fixture("delete_playlist.json")
    result = DeletePlaylist.model_validate(data)
    assert result.delete_playlist.delete_status is True


def test_smoke_add_tracks_to_playlist() -> None:
    """Verify AddTracksToPlaylist fixture parses the union success variant."""
    data = _load_fixture("add_tracks_to_playlist.json")
    result = AddTracksToPlaylist.model_validate(data)
    output = result.add_tracks_to_playlist
    assert output.typename__ == "PlaylistAddTracksOutput"
    assert output.added_track_ids == ["100000001", "100000002"]


def test_smoke_remove_tracks_from_playlist() -> None:
    """Verify RemoveTracksFromPlaylist fixture parses with removed track IDs."""
    data = _load_fixture("remove_tracks_from_playlist.json")
    result = RemoveTracksFromPlaylist.model_validate(data)
    assert result.remove_tracks_from_playlist.removed_track_ids == ["100000001", "100000002"]


def test_smoke_move_track_in_playlist() -> None:
    """Verify MoveTrackInPlaylist fixture parses with move status."""
    data = _load_fixture("move_track_in_playlist.json")
    result = MoveTrackInPlaylist.model_validate(data)
    assert result.move_track_in_playlist.move_status is True


def test_smoke_get_livestream() -> None:
    """Verify GetLivestream fixture parses with fields and media URLs."""
    data = _load_fixture("get_livestream.json")
    result = GetLivestream.model_validate(data)
    ls = result.livestream
    assert ls is not None
    assert ls.id == "12345"
    assert ls.name == "Deezer Pop"
    assert ls.is_on_stream is True
    assert ls.country == "FR"
    assert len(ls.media) == 2
    assert ls.media[0].url.startswith("https://")
    assert ls.media[0].codec is not None
    assert ls.media[0].codec.type_ == "hls"
    assert ls.cover is not None
    assert len(ls.cover.urls) == 1


# ---------------------------------------------------------------------------
# 9. Podcast query smoke tests
# ---------------------------------------------------------------------------


def test_smoke_get_podcast() -> None:
    """Verify GetPodcast fixture parses with episodes and rights."""
    data = _load_fixture("get_podcast.json")
    podcast = GetPodcast.model_validate(data).podcast
    assert podcast is not None
    assert podcast.id == "1234"
    assert podcast.display_title == "Tech Weekly"
    assert podcast.is_favorite is True
    assert podcast.type_ == PodcastType.EPISODIC
    assert podcast.is_advertising_allowed is True
    assert podcast.is_download_allowed is True
    assert podcast.rights.ads.available is True
    assert podcast.rights.sub.available is True
    assert len(podcast.episodes.edges) == 2
    ep = podcast.episodes.edges[0].node
    assert ep is not None
    assert ep.id == "ep_100"
    assert ep.title == "Episode 100: AI Revolution"
    assert ep.duration == 2400
    assert ep.media.url.startswith("https://")
    assert podcast.episodes.page_info.has_next_page is True


def test_smoke_get_podcast_episode() -> None:
    """Verify GetPodcastEpisode fixture parses with podcast and URL."""
    data = _load_fixture("get_podcast_episode.json")
    ep = GetPodcastEpisode.model_validate(data).podcast_episode
    assert ep is not None
    assert ep.id == "ep_100"
    assert ep.title == "Episode 100: AI Revolution"
    assert ep.duration == 2400
    assert ep.publication_date == "2025-07-10"
    assert ep.media.url.startswith("https://")
    assert ep.podcast.id == "1234"
    assert ep.podcast.display_title == "Tech Weekly"


def test_smoke_get_podcast_episodes_by_ids() -> None:
    """Verify GetPodcastEpisodesByIds fixture parses with nullable entries."""
    data = _load_fixture("get_podcast_episodes_by_ids.json")
    episodes = GetPodcastEpisodesByIds.model_validate(data).podcast_episodes_by_ids
    assert len(episodes) == 3
    assert episodes[0] is not None
    assert episodes[0].id == "ep_100"
    assert episodes[0].title == "Episode 100: AI Revolution"
    assert episodes[0].duration == 2400
    assert episodes[1] is not None
    assert episodes[1].id == "ep_099"
    assert episodes[2] is None


def test_smoke_get_favorite_podcasts() -> None:
    """Verify GetFavoritePodcasts fixture parses with pagination."""
    data = _load_fixture("get_favorite_podcasts.json")
    me = GetFavoritePodcasts.model_validate(data).me
    assert me is not None
    podcasts = me.user_favorites.podcasts
    assert podcasts is not None
    assert len(podcasts.edges) == 1
    node = podcasts.edges[0].node
    assert node is not None
    assert node.display_title == "Tech Weekly"
    assert podcasts.edges[0].favorited_at == "2025-07-01"
    assert podcasts.page_info.has_next_page is True


def test_smoke_get_podcast_episode_bookmarks() -> None:
    """Verify GetPodcastEpisodeBookmarks fixture parses with bookmark state."""
    data = _load_fixture("get_podcast_episode_bookmarks.json")
    me = GetPodcastEpisodeBookmarks.model_validate(data).me
    assert me is not None
    bookmarks = me.podcast_episode_bookmarks
    assert len(bookmarks.edges) == 1
    bm = bookmarks.edges[0].node
    assert bm is not None
    assert bm.position == 1200
    assert bm.is_played is False
    assert bm.episode.id == "ep_100"
    assert bm.episode.podcast.display_title == "Tech Weekly"


# ---------------------------------------------------------------------------
# 10. Podcast mutation smoke tests
# ---------------------------------------------------------------------------


def test_smoke_add_podcast_to_favorite() -> None:
    """Verify AddPodcastToFavorite fixture parses with returned podcast."""
    data = _load_fixture("add_podcast_to_favorite.json")
    result = AddPodcastToFavorite.model_validate(data)
    assert result.add_podcast_to_favorite.podcast.id == "1234"
    assert result.add_podcast_to_favorite.podcast.display_title == "Tech Weekly"
    assert result.add_podcast_to_favorite.favorited_at == "2025-07-10"


def test_smoke_remove_podcast_from_favorite() -> None:
    """Verify RemovePodcastFromFavorite fixture parses with returned podcast."""
    data = _load_fixture("remove_podcast_from_favorite.json")
    result = RemovePodcastFromFavorite.model_validate(data)
    assert result.remove_podcast_from_favorite.podcast is not None
    assert result.remove_podcast_from_favorite.podcast.id == "1234"


def test_smoke_bookmark_podcast_episode() -> None:
    """Verify BookmarkPodcastEpisode fixture parses with bookmark state."""
    data = _load_fixture("bookmark_podcast_episode.json")
    result = BookmarkPodcastEpisode.model_validate(data)
    assert result.bookmark_podcast_episode.status is True
    assert result.bookmark_podcast_episode.bookmark is not None
    assert result.bookmark_podcast_episode.bookmark.position == 600


def test_smoke_unbookmark_podcast_episode() -> None:
    """Verify UnbookmarkPodcastEpisode fixture parses with episode."""
    data = _load_fixture("unbookmark_podcast_episode.json")
    result = UnbookmarkPodcastEpisode.model_validate(data)
    assert result.unbookmark_podcast_episode.status is True
    assert result.unbookmark_podcast_episode.episode.id == "ep_100"


def test_smoke_mark_as_played_podcast_episode() -> None:
    """Verify MarkAsPlayedPodcastEpisode fixture parses with bookmark state."""
    data = _load_fixture("mark_as_played_podcast_episode.json")
    result = MarkAsPlayedPodcastEpisode.model_validate(data)
    assert result.mark_as_played_podcast_episode.status is True
    assert result.mark_as_played_podcast_episode.bookmark is not None
    assert result.mark_as_played_podcast_episode.bookmark.is_played is True


def test_smoke_mark_as_not_played_podcast_episode() -> None:
    """Verify MarkAsNotPlayedPodcastEpisode fixture parses with episode."""
    data = _load_fixture("mark_as_not_played_podcast_episode.json")
    result = MarkAsNotPlayedPodcastEpisode.model_validate(data)
    assert result.mark_as_not_played_podcast_episode.status is True
    assert result.mark_as_not_played_podcast_episode.episode.id == "ep_100"


# ---------------------------------------------------------------------------
# 11. Mix (Shaker) smoke tests
# ---------------------------------------------------------------------------


def test_smoke_get_artist_mix() -> None:
    """Verify GetArtistMix fixture parses with track results."""
    data = _load_fixture("get_artist_mix.json")
    mix = GetArtistMix.model_validate(data).artist_mix
    assert mix is not None
    assert len(mix.tracks) == 2
    track = mix.tracks[0].track
    assert track is not None
    assert track.id == "3135556"
    assert track.title == "Harder, Better, Faster, Stronger"
    assert track.duration == 226
    assert len(track.contributors.edges) == 1


def test_smoke_get_track_mix() -> None:
    """Verify GetTrackMix fixture parses with track results."""
    data = _load_fixture("get_track_mix.json")
    mix = GetTrackMix.model_validate(data).track_mix
    assert mix is not None
    assert len(mix.tracks) == 2
    track = mix.tracks[1].track
    assert track is not None
    assert track.id == "999001"
    assert track.title == "Get Lucky"
    assert len(track.contributors.edges) == 2


# ---------------------------------------------------------------------------
# 12. Audiobook smoke tests
# ---------------------------------------------------------------------------


def test_smoke_get_audiobook() -> None:
    """Verify GetAudiobook fixture parses with chapters and contributors."""
    data = _load_fixture("get_audiobook.json")
    audiobook = GetAudiobook.model_validate(data).audiobook
    assert audiobook is not None
    assert audiobook.id == "ab_1001"
    assert audiobook.display_title == "The Art of War"
    assert audiobook.is_favorite is True
    assert audiobook.chapters_count == 13
    assert audiobook.discs_count == 1
    assert audiobook.publisher == "Penguin Audio"
    assert audiobook.upc == "3610151234567"
    assert audiobook.is_taken_down is False
    assert len(audiobook.contributors.edges) == 2
    assert audiobook.contributors.edges[0].roles == ["AUTHOR"]
    assert audiobook.contributors.edges[0].node.name == "Sun Tzu"
    assert len(audiobook.chapters.edges) == 2
    ch = audiobook.chapters.edges[0].node
    assert ch is not None
    assert ch.id == "ch_001"
    assert ch.display_title == "Chapter 1: Laying Plans"
    assert ch.disk_info is not None
    assert ch.disk_info.chapter_position == 1
    assert audiobook.chapters.page_info.has_next_page is True


def test_smoke_get_audiobook_chapter() -> None:
    """Verify GetAudiobookChapter fixture parses with media and audiobook."""
    data = _load_fixture("get_audiobook_chapter.json")
    chapter = GetAudiobookChapter.model_validate(data).audiobook_chapter
    assert chapter is not None
    assert chapter.id == "ch_001"
    assert chapter.display_title == "Chapter 1: Laying Plans"
    assert chapter.duration == 420
    assert chapter.gain == -6.5
    assert chapter.audiobook.id == "ab_1001"
    assert chapter.audiobook.display_title == "The Art of War"
    assert chapter.media is not None
    assert chapter.media.token.payload
    assert chapter.media.rights.ads is not None
    assert chapter.media.rights.ads.available is True


def test_smoke_get_similar_tracks() -> None:
    """Verify GetSimilarTracks fixture parses with TrackFields."""
    data = _load_fixture("get_similar_tracks.json")
    track = GetSimilarTracks.model_validate(data).track
    assert track is not None
    recs = [t for t in track.recommended_tracks if t is not None]
    assert len(recs) == 3
    assert recs[0].id == "901"
    assert recs[0].title == "Similar Song One"
    assert recs[0].duration == 245
    assert recs[1].is_explicit is True
    assert recs[2].contributors.edges[0].node.name == "Third Artist"


def test_smoke_get_similar_artists() -> None:
    """Verify GetSimilarArtists fixture parses with ArtistFields."""
    data = _load_fixture("get_similar_artists.json")
    artist = GetSimilarArtists.model_validate(data).artist
    assert artist is not None
    assert artist.related_artist is not None
    nodes = [e.node for e in artist.related_artist.edges if e.node is not None]
    assert len(nodes) == 3
    assert nodes[0].id == "101"
    assert nodes[0].name == "Related Artist One"
    assert nodes[0].fans_count == 500000
    assert nodes[1].is_favorite is True
    assert nodes[2].bio is not None
    assert nodes[2].bio.full == "Full bio text here"


def test_smoke_get_favorite_audiobooks() -> None:
    """Verify GetFavoriteAudiobooks fixture parses with raw audiobook IDs."""
    data = _load_fixture("get_favorite_audiobooks.json")
    me = GetFavoriteAudiobooks.model_validate(data).me
    assert me is not None
    raw = me.favorites.raw_audiobooks
    assert raw is not None
    assert len(raw) == 3
    assert raw[0].id == "ab_1001"
    assert raw[0].favorited_at == "2025-11-15T10:30:00Z"
    assert raw[2].id == "ab_1003"


def test_smoke_get_favorite_tracks_summary() -> None:
    """Verify GetFavoriteTracksSummary fixture parses with the count and the newest favorite."""
    data = _load_fixture("get_favorite_tracks_summary.json")
    me = GetFavoriteTracksSummary.model_validate(data).me
    assert me is not None
    assert me.user_favorites.estimated_tracks_count == 16
    connection = me.user_favorites.tracks
    assert connection is not None
    newest = connection.edges[0]
    assert newest.favorited_at == "2026-10-20T13:31:44.000Z"
    assert newest.node is not None
    assert newest.node.id == "3935276381"


def test_smoke_get_favorite_albums_summary() -> None:
    """Verify GetFavoriteAlbumsSummary fixture parses with the count and the newest favorite."""
    data = _load_fixture("get_favorite_albums_summary.json")
    me = GetFavoriteAlbumsSummary.model_validate(data).me
    assert me is not None
    assert me.user_favorites.estimated_albums_count == 4
    connection = me.user_favorites.albums
    assert connection is not None
    newest = connection.edges[0]
    assert newest.favorited_at == "2026-12-01T10:00:00.000Z"
    assert newest.node is not None
    assert newest.node.id == "302127"


def test_smoke_get_favorite_artists_summary() -> None:
    """Verify GetFavoriteArtistsSummary fixture parses with the count and the newest favorite."""
    data = _load_fixture("get_favorite_artists_summary.json")
    me = GetFavoriteArtistsSummary.model_validate(data).me
    assert me is not None
    assert me.user_favorites.estimated_artists_count == 19
    connection = me.user_favorites.artists
    assert connection is not None
    newest = connection.edges[0]
    assert newest.favorited_at == "2026-10-05T12:00:00.000Z"
    assert newest.node is not None
    assert newest.node.id == "27"


def test_smoke_get_favorite_albums_summary_empty() -> None:
    """Verify GetFavoriteAlbumsSummary parses a user without favorite albums."""
    data = _load_fixture("get_favorite_albums_summary_empty.json")
    me = GetFavoriteAlbumsSummary.model_validate(data).me
    assert me is not None
    assert me.user_favorites.estimated_albums_count == 0
    assert me.user_favorites.albums is not None
    assert me.user_favorites.albums.edges == []


def test_smoke_add_audiobook_to_favorite() -> None:
    """Verify AddAudiobookToFavorite fixture parses."""
    data = _load_fixture("add_audiobook_to_favorite.json")
    result = AddAudiobookToFavorite.model_validate(data)
    assert result.add_audiobook_to_favorite.id == "ab_1001"
    assert result.add_audiobook_to_favorite.favorited_at


def test_smoke_remove_audiobook_from_favorite() -> None:
    """Verify RemoveAudiobookFromFavorite fixture parses."""
    data = _load_fixture("remove_audiobook_from_favorite.json")
    result = RemoveAudiobookFromFavorite.model_validate(data)
    assert result.remove_audiobook_from_favorite.id == "ab_1001"


# ---------------------------------------------------------------------------
# 13. Music Together (Shaker) smoke tests
# ---------------------------------------------------------------------------


def test_smoke_get_music_together_groups() -> None:
    """Verify GetMusicTogetherGroups fixture parses with group list."""
    data = _load_fixture("get_music_together_groups.json")
    me = GetMusicTogetherGroups.model_validate(data).me
    assert me is not None
    assert me.music_together_group_count == 2
    groups = me.music_together_groups
    assert len(groups.edges) == 1
    group = groups.edges[0].node
    assert group is not None
    assert group.id == "mt_group_001"
    assert group.name == "Road Trip Vibes"
    assert group.is_ready is True
    assert group.is_family is False
    assert group.estimated_members_count == 3
    assert len(group.members.edges) == 2
    assert group.members.edges[0].node is not None
    assert group.members.edges[0].node.name == "Alice"
    assert groups.page_info.has_next_page is True


def test_smoke_get_music_together_group() -> None:
    """Verify GetMusicTogetherGroup fixture parses with members and tracklists."""
    data = _load_fixture("get_music_together_group.json")
    group = GetMusicTogetherGroup.model_validate(data).music_together_group
    assert group is not None
    assert group.id == "mt_group_001"
    assert group.name == "Road Trip Vibes"
    # Members with affinity
    assert len(group.members.edges) == 1
    assert group.members.edges[0].affinity is not None
    assert group.members.edges[0].affinity.compatibility_score == 85
    # Suggested tracklist
    st = group.suggested_tracklist
    assert st is not None
    assert st.is_refreshing is False
    assert st.tracklist is not None
    tracks = st.tracklist.tracks
    assert len(tracks.edges) == 1
    assert tracks.edges[0].node is not None
    assert tracks.edges[0].node.title == "Harder, Better, Faster, Stronger"
    assert tracks.edges[0].metadata is not None
    assert tracks.edges[0].metadata.music_together is not None
    origin = tracks.edges[0].metadata.music_together.track_origin
    assert origin is not None
    assert len(origin) > 0
    assert origin[0] is not None
    assert origin[0].member.name == "Alice"
    # Curated tracklist (Playlist)
    curated = group.curated_tracklist
    assert curated is not None
    assert curated.title == "Road Trip Vibes - Curated"


def test_smoke_get_music_together_affinity() -> None:
    """Verify GetMusicTogetherAffinity fixture parses with discovery content."""
    data = _load_fixture("get_music_together_affinity.json")
    affinity = GetMusicTogetherAffinity.model_validate(data).music_together_affinity
    assert affinity is not None
    assert affinity.compatibility_score == 85
    assert affinity.member.name == "Bob"
    assert len(affinity.discovery_tracks.edges) == 1
    assert affinity.discovery_tracks.edges[0].node is not None
    assert affinity.discovery_tracks.edges[0].node.title == "Harder, Better, Faster, Stronger"
    assert len(affinity.discovery_artists.edges) == 1
    assert affinity.discovery_artists.edges[0].node is not None
    assert affinity.discovery_artists.edges[0].node.name == "Daft Punk"


def test_smoke_music_together_create_group() -> None:
    """Verify MusicTogetherCreateGroup fixture parses the success variant."""
    data = _load_fixture("music_together_create_group.json")
    result = MusicTogetherCreateGroup.model_validate(data)
    output = result.music_together_create_group
    assert output.typename__ == "MusicTogetherCreateGroupOutput"
    assert output.group.id == "mt_group_new"
    assert output.group.name == "Weekend Jams"


def test_smoke_music_together_join_group() -> None:
    """Verify MusicTogetherJoinGroup fixture parses the success variant."""
    data = _load_fixture("music_together_join_group.json")
    result = MusicTogetherJoinGroup.model_validate(data)
    output = result.music_together_join_group
    assert output.typename__ == "MusicTogetherJoinGroupOutput"
    assert output.group.estimated_members_count == 4


def test_smoke_music_together_leave_group() -> None:
    """Verify MusicTogetherLeaveGroup fixture parses the success variant."""
    data = _load_fixture("music_together_leave_group.json")
    result = MusicTogetherLeaveGroup.model_validate(data)
    output = result.music_together_leave_group
    assert output.typename__ == "MusicTogetherLeaveGroupOutput"
    assert output.group is not None
    assert output.group.id == "mt_group_001"


def test_smoke_music_together_generate_group_name() -> None:
    """Verify MusicTogetherGenerateGroupName fixture parses."""
    data = _load_fixture("music_together_generate_group_name.json")
    result = MusicTogetherGenerateGroupName.model_validate(data)
    assert result.music_together_generate_group_name.name == "Sunset Harmonies"


# ---------------------------------------------------------------------------
# 14. Recommendation bans, Flow tuner, batch lookups and podcast news
# ---------------------------------------------------------------------------


def test_smoke_get_latest_podcast_episodes() -> None:
    """Verify GetLatestPodcastEpisodes fixture parses IDs and publication dates."""
    data = _load_fixture("get_latest_podcast_episodes.json")
    me = GetLatestPodcastEpisodes.model_validate(data).me
    assert me is not None
    episodes = me.raw_latest_podcast_episodes
    assert [e.id for e in episodes] == ["900000002", "900000001"]
    assert episodes[0].publication_date == "2026-01-15T16:00:00.000Z"


def test_smoke_get_banned_tracks() -> None:
    """Verify GetBannedTracks fixture parses the ban date and a full track."""
    data = _load_fixture("get_banned_tracks.json")
    me = GetBannedTracks.model_validate(data).me
    assert me is not None
    banned = me.banned_from_recommendation
    assert banned.estimated_tracks_count == 1
    assert banned.tracks is not None
    edge = banned.tracks.edges[0]
    assert edge.banned_at == "2026-01-10T08:38:22.000Z"
    assert edge.node is not None
    assert edge.node.id == "3135556"
    assert edge.node.is_banned_from_recommendation is True
    assert banned.tracks.page_info.has_next_page is False


def test_smoke_get_banned_artists() -> None:
    """Verify GetBannedArtists fixture parses the ban date and a full artist."""
    data = _load_fixture("get_banned_artists.json")
    me = GetBannedArtists.model_validate(data).me
    assert me is not None
    banned = me.banned_from_recommendation
    assert banned.estimated_artists_count == 1
    assert banned.artists is not None
    edge = banned.artists.edges[0]
    assert edge.banned_at == "2026-01-10T08:40:00.000Z"
    assert edge.node is not None
    assert edge.node.name == "Daft Punk"
    assert edge.node.is_banned_from_recommendation is True


def test_smoke_get_flow_tuner() -> None:
    """Verify GetFlowTuner fixture parses the tuner value."""
    data = _load_fixture("get_flow_tuner.json")
    me = GetFlowTuner.model_validate(data).me
    assert me is not None
    assert me.flow_tuner.discovery_tuner == "DEFAULT"


def test_smoke_set_flow_discovery_tuner() -> None:
    """Verify SetFlowDiscoveryTuner fixture parses the new tuner value."""
    data = _load_fixture("set_flow_discovery_tuner.json")
    result = SetFlowDiscoveryTuner.model_validate(data)
    assert result.set_flow_discovery_tuner.discovery_tuner == "DISCOVERY"


def test_smoke_get_tracks_by_ids() -> None:
    """Verify GetTracksByIds fixture parses tracks and keeps unknown IDs as None."""
    data = _load_fixture("get_tracks_by_ids.json")
    tracks = GetTracksByIds.model_validate(data).tracks_by_ids
    assert len(tracks) == 2
    assert tracks[0] is not None
    assert tracks[0].id == "3135556"
    assert tracks[0].gain == -8.2
    assert tracks[0].media is not None
    assert tracks[0].media.estimated_sizes.flac_24 == 84510760
    assert tracks[1] is None


def test_smoke_get_infinite_track_mix() -> None:
    """Verify GetInfiniteTrackMix fixture parses the track IDs."""
    data = _load_fixture("get_infinite_track_mix.json")
    mix = GetInfiniteTrackMix.model_validate(data).raw_infinite_track_mix
    assert [t.id for t in mix.tracks] == ["3135554", "3155977", "10284909"]


def test_smoke_get_family() -> None:
    """Verify GetFamily fixture parses the admin, a profile and an independent account."""
    data = _load_fixture("get_family.json")
    me = GetFamily.model_validate(data).me
    assert me is not None
    assert me.family is not None
    assert me.family.main.id == me.id
    assert [(m.id, m.permissions.is_loggable_as) for m in me.family.linked] == [
        ("2002", True),
        ("3003", False),
    ]


def test_smoke_push_queue_state() -> None:
    """Verify PushQueueState fixture parses the new queue state version."""
    data = _load_fixture("push_queue_state.json")
    result = PushQueueState.model_validate(data).push_queue_state
    assert isinstance(result, PushQueueStatePushQueueStatePushQueueStateOutput)
    assert result.version == "01a1a613-c68c-731f-8677-15d9c535adbb"


def test_smoke_push_queue_state_conflict() -> None:
    """Verify a PushQueueState conflict parses the version it conflicts with."""
    data = _load_fixture("push_queue_state_conflict.json")
    result = PushQueueState.model_validate(data).push_queue_state
    assert isinstance(result, PushQueueStatePushQueueStatePushQueueStateError)
    assert result.is_bad_request is False
    assert result.conflict is not None
    assert result.conflict.current is not None
    assert result.conflict.current.version == "01a1a63d-1f5b-7d29-ae26-099eb9c20ab7"


@pytest.mark.asyncio
async def test_execute_sends_input_types_by_their_graphql_names() -> None:
    """Verify an input type variable is sent as JSON with the API's field names."""
    client = DeezerGQLClient(arl="test_arl")
    client._jwt = _make_jwt(exp=time.time() + 600)  # noqa: SLF001
    client._jwt_expires_at = time.time() + 600  # noqa: SLF001
    state = PushQueueStateInput(
        clientDetails=PushQueueStateClientDetailsInput(
            localQueueID="queue", locallyUpdatedAt="2026-11-04T10:21:16.223Z"
        ),
        mediaList=[PushQueueMediaInput(id="1", type=MediaTypeInput.TRACK, unshuffledPosition=0)],
        position=0,
        queueConfiguration="{}",
        repeatMode=RepeatModeInput.NONE,
    )
    gql_cm = _mock_post_context_manager(
        json.dumps({"data": _load_fixture("push_queue_state.json")}).encode()
    )

    # the generated client runs on the generated copy of the base client
    with patch("deezer_python_gql.generated.base_client.ClientSession") as mock_cls:
        mock_instance = MagicMock()
        mock_instance.post = MagicMock(return_value=gql_cm)
        mock_instance.close = AsyncMock()
        mock_cls.return_value = mock_instance

        await client.push_queue_state(input=state)

    sent = mock_instance.post.call_args.kwargs["json"]["variables"]["input"]
    assert sent["clientDetails"]["localQueueID"] == "queue"
    assert sent["mediaList"] == [
        {
            "id": "1",
            "type": "TRACK",
            "contextId": None,
            "localQueueItemId": None,
            "unshuffledPosition": 0,
        }
    ]
    assert sent["repeatMode"] == "NONE"
