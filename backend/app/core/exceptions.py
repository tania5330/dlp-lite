class DLPError(Exception):
    code = "DLP-GEN-000"
    status = 500
    message = "Error interno"

    def __init__(self, message: str | None = None, **extra):
        self.message = message or self.message
        self.extra = extra
        super().__init__(self.message)


class NotFoundError(DLPError):
    code = "DLP-DB-404"
    status = 404
    message = "Recurso no encontrado"


class PermissionDeniedError(DLPError):
    code = "DLP-AUTH-006"
    status = 403
    message = "Permisos insuficientes"
