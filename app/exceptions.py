class DomainError(Exception):
    def __init__(self, status_code: int, code: str, detail: str):
        self.status_code = status_code
        self.code = code
        self.detail = detail
        super().__init__(detail)


class TransitionNotAllowed(DomainError):
    def __init__(self, state: str, action: str):
        super().__init__(409, 'TRANSITION_NOT_ALLOWED', f'Действие {action} недопустимо в состоянии {state}')


class Forbidden(DomainError):
    def __init__(self):
        super().__init__(403, 'FORBIDDEN', 'Роль не имеет права выполнять это действие')


class InvalidData(DomainError):
    def __init__(self, detail: str):
        super().__init__(422, 'VALIDATION_ERROR', detail)


class EntityNotFound(DomainError):
    def __init__(self):
        super().__init__(404, 'NOT_FOUND', 'Выпускная работа не найдена')
