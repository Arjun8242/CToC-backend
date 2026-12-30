from app.main import app


def test_e15_operation_contracts():
    spec = app.openapi()
    paths = spec["paths"]
    orders = "/api/v1/orders"
    detail = orders + "/{id}"
    operations = [
        ("/health", "get", "200", {"500"}),
        ("/api/v1/auth/token", "post", "200", {"500"}),
        (orders, "get", "200", set()),
        (orders, "post", "201", {"409", "429"}),
        (detail, "get", "200", {"404"}),
        (detail, "patch", "200", {"404", "409", "429"}),
        (detail + "/cancel", "post", "200", {"404", "409", "429"}),
    ]
    for path, method, status, errors in operations:
        operation = paths[path][method]
        responses = operation["responses"]
        success = responses[status]["content"]["application/json"]
        assert success["schema"]
        if path != "/api/v1/auth/token":
            assert "data" in success["example"]
        if path in ("/health", "/api/v1/auth/token"):
            assert not operation.get("security")
        else:
            errors = errors | {"401", "422", "500", "503"}
            assert operation["security"] == [{"HTTPBearer": []}]
        for code in errors:
            schema = responses[code]["content"]["application/json"]["schema"]
            assert schema["$ref"] == "#/components/schemas/ErrorResponse"
        if "429" in errors:
            assert "Retry-After" in responses["429"]["headers"]
        if "requestBody" in operation:
            schema = operation["requestBody"]["content"]["application/json"]["schema"]
            assert schema["examples"]
