from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, EmailStr
from typing import Literal, Optional
import re

app = FastAPI(title="IT Asset Management API")

# ==========================
# Database giả lập
# ==========================

assets = [
    {
        "id": 1,
        "serial_number": "SN-MAC-01",
        "model": "MacBook Pro M3",
        "stock_available": 5,
        "status": "READY"
    },
    {
        "id": 2,
        "serial_number": "SN-DELL-02",
        "model": "Dell UltraSharp 27",
        "stock_available": 10,
        "status": "READY"
    },
    {
        "id": 3,
        "serial_number": "SN-THINK-03",
        "model": "ThinkPad X1 Carbon",
        "stock_available": 0,
        "status": "REPAIRING"
    }
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]


# ==========================
# Pydantic Models
# ==========================

class AssetCreate(BaseModel):
    serial_number: str = Field(..., min_length=2)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]


class AssetResponse(AssetCreate):
    id: int


class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: EmailStr
    allocated_quantity: int = Field(..., gt=0)
    start_date: str
    duration_months: int = Field(..., ge=1, le=12)


class AllocationResponse(AllocationCreate):
    id: int


# ==========================
# Assets APIs
# ==========================

@app.post(
    "/assets",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED
)
def create_asset(asset: AssetCreate):

    for item in assets:
        if item["serial_number"] == asset.serial_number:
            raise HTTPException(
                status_code=400,
                detail="Serial number already exists"
            )

    new_asset = {
        "id": len(assets) + 1,
        **asset.model_dump()
    }

    assets.append(new_asset)
    return new_asset


@app.get("/assets", response_model=list[AssetResponse])
def get_assets(
        keyword: Optional[str] = Query(None),
        status_filter: Optional[
            Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]
        ] = Query(None, alias="status"),
        min_stock: Optional[int] = Query(None, ge=0)
):

    result = assets

    if keyword:
        pattern = re.compile(keyword, re.IGNORECASE)
        result = [
            a for a in result
            if pattern.search(a["serial_number"])
            or pattern.search(a["model"])
        ]

    if status_filter:
        result = [
            a for a in result
            if a["status"] == status_filter
        ]

    if min_stock is not None:
        result = [
            a for a in result
            if a["stock_available"] >= min_stock
        ]

    return result


@app.get("/assets/{asset_id}", response_model=AssetResponse)
def get_asset(asset_id: int):

    for asset in assets:
        if asset["id"] == asset_id:
            return asset

    raise HTTPException(
        status_code=404,
        detail="Asset not found"
    )


@app.put("/assets/{asset_id}", response_model=AssetResponse)
def update_asset(asset_id: int, update: AssetCreate):

    for index, asset in enumerate(assets):

        if asset["id"] == asset_id:

            for other in assets:
                if (
                    other["serial_number"] == update.serial_number
                    and other["id"] != asset_id
                ):
                    raise HTTPException(
                        status_code=400,
                        detail="Serial number already exists"
                    )

            assets[index] = {
                "id": asset_id,
                **update.model_dump()
            }

            return assets[index]

    raise HTTPException(
        status_code=404,
        detail="Asset not found"
    )


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):

    for index, asset in enumerate(assets):

        if asset["id"] == asset_id:
            assets.pop(index)
            return {"message": "Asset deleted successfully"}

    raise HTTPException(
        status_code=404,
        detail="Asset not found"
    )


# ==========================
# Allocation APIs
# ==========================

@app.post(
    "/allocations",
    response_model=AllocationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_allocation(data: AllocationCreate):

    asset = None

    for a in assets:
        if a["id"] == data.asset_id:
            asset = a
            break

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    if asset["status"] != "READY":
        raise HTTPException(
            status_code=400,
            detail="Asset is not ready for allocation"
        )

    if data.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=400,
            detail="Insufficient stock available"
        )

    asset["stock_available"] -= data.allocated_quantity

    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    new_allocation = {
        "id": len(allocations) + 1,
        **data.model_dump()
    }

    allocations.append(new_allocation)

    return new_allocation


@app.get("/allocations", response_model=list[AllocationResponse])
def get_allocations():
    return allocations