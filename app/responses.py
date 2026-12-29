from pydantic import BaseModel


class ApiResponse[T](BaseModel):
    data: T


class ErrorField(BaseModel):
    path: str
    type: str


class ErrorDetails(BaseModel):
    code: str
    fields: list[ErrorField]


class ErrorResponse(BaseModel):
    error: ErrorDetails
