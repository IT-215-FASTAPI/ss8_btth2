import re
from datetime import datetime
from typing import Any, List, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

app = FastAPI(title="IT Asset Management API")

# ------------------------------------------------------------------
# In-memory data
# ------------------------------------------------------------------

assets: List[dict] = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"},
]

allocations: List[dict] = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12,
    }
]

VALID_ASSET_STATUS = {"READY", "ALLOCATED", "REPAIRING", "SCRAPPED"}
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


def next_id(items: List[dict]) -> int:
    return (max((i["id"] for i in items), default=0)) + 1


# ------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------

class Asset(BaseModel):
    id: int
    serial_number: str
    model: str
    stock_available: int
    status: str


class AssetCreate(BaseModel):
    serial_number: str
    model: str
    stock_available: int
    status: str = "READY"

    @field_validator("serial_number")
    @classmethod
    def validate_serial(cls, v: str) -> str:
        if v is None or len(v.strip()) == 0:
            raise ValueError("serial_number không được để rỗng.")
        return v

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        if v is None or not (2 <= len(v.strip()) <= 255):
            raise ValueError("model bắt buộc điền thông tin, độ dài từ 2 đến 255 ký tự.")
        return v

    @field_validator("stock_available")
    @classmethod
    def validate_stock(cls, v: int) -> int:
        if v is None or v < 0:
            raise ValueError("stock_available phải là số nguyên lớn hơn hoặc bằng 0.")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_ASSET_STATUS:
            raise ValueError(f"status chỉ được nhận một trong các giá trị: {', '.join(VALID_ASSET_STATUS)}.")
        return v


class AssetUpdate(BaseModel):
    serial_number: Optional[str] = None
    model: Optional[str] = None
    stock_available: Optional[int] = None
    status: Optional[str] = None

    @field_validator("serial_number")
    @classmethod
    def validate_serial(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v.strip()) == 0:
            raise ValueError("serial_number không được để rỗng.")
        return v

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not (2 <= len(v.strip()) <= 255):
            raise ValueError("model bắt buộc điền thông tin, độ dài từ 2 đến 255 ký tự.")
        return v

    @field_validator("stock_available")
    @classmethod
    def validate_stock(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v < 0:
            raise ValueError("stock_available phải là số nguyên lớn hơn hoặc bằng 0.")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_ASSET_STATUS:
            raise ValueError(f"status chỉ được nhận một trong các giá trị: {', '.join(VALID_ASSET_STATUS)}.")
        return v


class Allocation(BaseModel):
    id: int
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: str
    duration_months: int


class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: str
    duration_months: int

    @field_validator("employee_email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        if v is None or not EMAIL_REGEX.match(v.strip()):
            raise ValueError("employee_email không đúng định dạng email hợp lệ.")
        return v

    @field_validator("allocated_quantity")
    @classmethod
    def validate_quantity(cls, v: int) -> int:
        if v is None or v <= 0:
            raise ValueError("allocated_quantity phải là số nguyên lớn hơn 0.")
        return v

    @field_validator("duration_months")
    @classmethod
    def validate_duration(cls, v: int) -> int:
        if v is None or not (1 <= v <= 12):
            raise ValueError("duration_months phải nằm trong khoảng từ 1 đến 12 tháng.")
        return v

    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except (ValueError, TypeError):
            raise ValueError("start_date phải có định dạng YYYY-MM-DD.")
        return v


class APIResponseModel(BaseModel):
    status: str
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
    timestamp: str
    path: str


def create_response(status: str, message: str, path: str, data: Any = None, error: Optional[str] = None):
    return {
        "status": status,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now().isoformat(),
        "path": path,
    }


# ------------------------------------------------------------------
# Exception handlers
# ------------------------------------------------------------------

@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    body = create_response(
        status="fail",
        message="Yêu cầu không thể thực hiện.",
        path=request.url.path,
        data=None,
        error=exc.detail,
    )
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = "; ".join(err.get("msg", "Dữ liệu không hợp lệ.") for err in exc.errors())
    body = create_response(
        status="fail",
        message="Dữ liệu đầu vào không hợp lệ.",
        path=request.url.path,
        data=None,
        error=errors,
    )
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=body)


# ------------------------------------------------------------------
# Asset endpoints
# ------------------------------------------------------------------

@app.post(
    "/assets",
    tags=["Assets"],
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponseModel,
)
def create_asset(payload: AssetCreate, request: Request):
    if any(a["serial_number"].lower() == payload.serial_number.lower() for a in assets):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"serial_number '{payload.serial_number}' đã tồn tại trong hệ thống.",
        )

    new_asset = {
        "id": next_id(assets),
        "serial_number": payload.serial_number,
        "model": payload.model,
        "stock_available": payload.stock_available,
        "status": payload.status,
    }
    assets.append(new_asset)

    return create_response(
        status="success",
        message="Khai báo tài sản thiết bị mới thành công.",
        path=request.url.path,
        data=Asset(**new_asset),
    )


@app.get(
    "/assets",
    tags=["Assets"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_assets(
    request: Request,
    keyword: Optional[str] = None,
    min_stock: Optional[int] = None,
):
    status_param = request.query_params.get("status")

    result = assets

    if keyword:
        kw = keyword.lower()
        result = [a for a in result if kw in a["serial_number"].lower() or kw in a["model"].lower()]

    if status_param:
        result = [a for a in result if a["status"] == status_param]

    if min_stock is not None:
        result = [a for a in result if a["stock_available"] >= min_stock]

    data = [Asset(**a) for a in result]

    return create_response(
        status="success",
        message="Lấy thành công danh mục tài sản thiết bị.",
        path=request.url.path,
        data=data,
    )


@app.get(
    "/assets/{asset_id}",
    tags=["Assets"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_asset(asset_id: int, request: Request):
    for a in assets:
        if a["id"] == asset_id:
            return create_response(
                status="success",
                message=f"Lấy thành công tài sản thiết bị có mã {asset_id}.",
                path=request.url.path,
                data=Asset(**a),
            )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Asset not found",
    )


@app.put(
    "/assets/{asset_id}",
    tags=["Assets"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def update_asset(asset_id: int, payload: AssetUpdate, request: Request):
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )

    if payload.serial_number is not None:
        if any(a["serial_number"].lower() == payload.serial_number.lower() and a["id"] != asset_id for a in assets):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"serial_number '{payload.serial_number}' đã tồn tại trong hệ thống.",
            )
        asset["serial_number"] = payload.serial_number

    if payload.model is not None:
        asset["model"] = payload.model

    if payload.stock_available is not None:
        asset["stock_available"] = payload.stock_available

    if payload.status is not None:
        asset["status"] = payload.status

    return create_response(
        status="success",
        message=f"Cập nhật thành công tài sản thiết bị có mã {asset_id}.",
        path=request.url.path,
        data=Asset(**asset),
    )


@app.delete(
    "/assets/{asset_id}",
    tags=["Assets"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def delete_asset(asset_id: int, request: Request):
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )

    assets.remove(asset)

    return create_response(
        status="success",
        message=f"Xóa thành công tài sản thiết bị có mã {asset_id}.",
        path=request.url.path,
        data=None,
    )


# ------------------------------------------------------------------
# Allocation endpoints
# ------------------------------------------------------------------

@app.post(
    "/allocations",
    tags=["Allocations"],
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponseModel,
)
def create_allocation(payload: AllocationCreate, request: Request):
    asset = next((a for a in assets if a["id"] == payload.asset_id), None)

    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found",
        )

    if asset["status"] != "READY":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tài sản '{asset['serial_number']}' hiện không ở trạng thái READY.",
        )

    if payload.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Số lượng cấp phát ({payload.allocated_quantity}) vượt quá số lượng tồn kho khả dụng "
                f"của tài sản ({asset['stock_available']})."
            ),
        )

    new_allocation = {
        "id": next_id(allocations),
        "asset_id": payload.asset_id,
        "employee_email": payload.employee_email,
        "allocated_quantity": payload.allocated_quantity,
        "start_date": payload.start_date,
        "duration_months": payload.duration_months,
    }
    allocations.append(new_allocation)

    # Cập nhật tồn kho khả dụng sau khi cấp phát thành công
    asset["stock_available"] -= payload.allocated_quantity
    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    return create_response(
        status="success",
        message="Đăng ký cấp phát thiết bị thành công.",
        path=request.url.path,
        data=Allocation(**new_allocation),
    )


@app.get(
    "/allocations",
    tags=["Allocations"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_allocations(request: Request):
    data = [Allocation(**a) for a in allocations]

    return create_response(
        status="success",
        message="Lấy thành công danh sách lịch sử cấp phát.",
        path=request.url.path,
        data=data,
    )