from fastapi import HTTPException


def not_available(code: str, message: str) -> HTTPException:
    """Honest 501 for data/model outputs that do not exist yet.

    We never fabricate prices or forecasts to fill a response.
    """
    return HTTPException(status_code=501, detail={"code": code, "message": message})


def not_found(resource: str) -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": f"{resource}_not_found", "message": f"{resource} not found"},
    )
