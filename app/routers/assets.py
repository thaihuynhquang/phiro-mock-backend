from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.config import Settings
from app.cursors import CursorError, decode_cursor, encode_cursor, filter_key
from app.data import Asset, Library, filter_assets
from app.deps import get_library, get_settings, public_url
from app.errors import ApiError, ErrorResponse, error_example
from app.schemas import AssetOut, AssetPage, AssetStatus

router = APIRouter(prefix="/api", tags=["assets"])


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def _asset_out(asset: Asset, settings: Settings) -> AssetOut:
    return AssetOut(
        id=asset.id,
        name=asset.name,
        project=asset.project,
        status=asset.status,  # type: ignore[arg-type]
        created_at=asset.created_at,
        width=asset.width,
        height=asset.height,
        url=public_url(settings, f"/img/assets/{asset.id}.png"),
    )


@router.get(
    "/assets",
    response_model=AssetPage,
    summary="List assets (cursor pagination)",
    description=(
        "Returns one page of assets, newest first (ties by `id`). Pass `next_cursor` back as "
        "`cursor` to get the next page, with the same filters; it is `null` on the last page. "
        "`total` counts all assets matching the filters. An empty filter value means no filter."
    ),
    responses={422: {"model": ErrorResponse, "description": "Invalid parameter or cursor"}},
)
async def list_assets(
    library: Annotated[Library, Depends(get_library)],
    settings: Annotated[Settings, Depends(get_settings)],
    cursor: Annotated[
        str | None, Query(description="`next_cursor` from the previous page.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200, description="Page size, 1–200.")] = 50,
    project: Annotated[str | None, Query(description="Exact project name.")] = None,
    status: Annotated[AssetStatus | Literal[""] | None, Query(description="Asset status.")] = None,
    q: Annotated[
        str | None, Query(max_length=100, description="Case-insensitive search in `name`.")
    ] = None,
) -> AssetPage:
    project_filter = _blank_to_none(project)
    status_filter = status or None
    q_filter = _blank_to_none(q)
    q_filter = q_filter.casefold() if q_filter else None

    key = filter_key(project_filter, status_filter, q_filter)
    matches = filter_assets(library.assets, project_filter, status_filter, q_filter)
    offset = 0
    if cursor:
        try:
            offset = decode_cursor(cursor, key)
        except CursorError as exc:
            raise ApiError(422, "invalid_cursor", str(exc)) from exc
        if not 0 < offset < len(matches):
            raise ApiError(422, "invalid_cursor", "Cursor is out of range.")

    page = matches[offset : offset + limit]
    end = offset + len(page)
    return AssetPage(
        items=[_asset_out(a, settings) for a in page],
        next_cursor=encode_cursor(end, key) if end < len(matches) else None,
        total=len(matches),
    )


@router.get(
    "/assets/{asset_id}",
    response_model=AssetOut,
    summary="Get one asset",
    description=(
        "Returns one asset by `id` (e.g. `ast_00042`), with the same fields as an item of "
        "`GET /api/assets`. Use it when the asset is not in a page the client already has, "
        "for example when a product page opens from a direct link."
    ),
    responses={404: error_example("Unknown asset id", "not_found", "Asset ast_99999 not found.")},
)
async def get_asset(
    asset_id: str,
    library: Annotated[Library, Depends(get_library)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AssetOut:
    asset = library.assets_by_id.get(asset_id)
    if asset is None:
        raise ApiError(404, "not_found", f"Asset {asset_id} not found.")
    return _asset_out(asset, settings)
