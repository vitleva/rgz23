from app.exceptions import Forbidden, InvalidData, TransitionNotAllowed

# Как в ЛР3: базовый класс запрещает переходы, конкретные состояния
# перечисляют разрешённые действия и реализуют их методы.
ACTION_ROLES = {
    'submit': 'student', 'record_supervisor': 'supervisor',
    'start_checks': 'system', 'return_for_revision': 'system',
    'record_norm': 'norm_controller', 'record_review': 'reviewer',
    'admit': 'system', 'reject': 'system', 'expire': 'system',
}
ACTION_FIELDS = {
    'submit': {'title', 'document_url'},
    'record_supervisor': {'supervisor_approved'},
    'record_norm': {'norm_passed'}, 'record_review': {'review_positive'},
}


def require(condition, detail):
    if not condition:
        raise InvalidData(detail)


class ThesisState:
    name = ''
    allowed = frozenset()

    def actions_for(self, role):
        return sorted(action for action in self.allowed if ACTION_ROLES[action] == role)

    def execute(self, thesis, action, role, data):
        if action in ACTION_ROLES and ACTION_ROLES[action] != role:
            raise Forbidden()
        if action not in self.allowed:
            raise TransitionNotAllowed(self.name, action)
        fields = data.model_fields_set - {'comment'}
        require(fields <= ACTION_FIELDS.get(action, set()), 'Переданы поля, недопустимые для действия')
        require(all(getattr(data, f) is not None for f in fields), 'Переданные поля не могут быть null')
        return getattr(self, action)(thesis, data)


class Draft(ThesisState):
    name = 'draft'
    allowed = frozenset({'submit'})

    def submit(self, thesis, data):
        for field in ('title', 'document_url'):
            if field in data.model_fields_set:
                setattr(thesis, field, getattr(data, field))
        thesis.supervisor_approved = None
        thesis.norm_passed = None
        thesis.review_positive = None
        return SupervisorReview()


class SupervisorReview(ThesisState):
    name = 'supervisor_review'
    allowed = frozenset({'record_supervisor'})

    def record_supervisor(self, thesis, data):
        require(data.supervisor_approved is not None, 'Укажите supervisor_approved')
        thesis.supervisor_approved = data.supervisor_approved
        return SupervisorChecked()


class SupervisorChecked(ThesisState):
    name = 'supervisor_checked'
    allowed = frozenset({'start_checks', 'return_for_revision'})

    def start_checks(self, thesis, data):
        require(thesis.supervisor_approved is True, 'Руководитель не согласовал ВКР')
        return Checks()

    def return_for_revision(self, thesis, data):
        require(thesis.supervisor_approved is False, 'Возврат возможен только при отрицательном решении руководителя')
        return Revision()


class Revision(Draft):
    name = 'revision'
    allowed = frozenset({'submit', 'expire'})

    def expire(self, thesis, data):
        # По методичке время не проверяется: system имитирует таймер 7 суток.
        return Expired()


class Checks(ThesisState):
    name = 'checks'
    allowed = frozenset({'record_norm', 'record_review'})

    def _after_branch(self, thesis):
        if thesis.norm_passed is not None and thesis.review_positive is not None:
            return ChecksDone()
        return Checks()

    def record_norm(self, thesis, data):
        require(thesis.norm_passed is None, 'Нормоконтроль уже выполнен')
        require(data.norm_passed is not None, 'Укажите norm_passed')
        thesis.norm_passed = data.norm_passed
        return self._after_branch(thesis)

    def record_review(self, thesis, data):
        require(thesis.review_positive is None, 'Рецензия уже зарегистрирована')
        require(data.review_positive is not None, 'Укажите review_positive')
        thesis.review_positive = data.review_positive
        return self._after_branch(thesis)


class ChecksDone(ThesisState):
    name = 'checks_done'
    allowed = frozenset({'admit', 'reject'})

    def admit(self, thesis, data):
        require(thesis.norm_passed is True and thesis.review_positive is True, 'Не все проверки положительные')
        return Admitted()

    def reject(self, thesis, data):
        require(thesis.norm_passed is False or thesis.review_positive is False, 'Обе проверки положительные')
        return Rejected()


class Admitted(ThesisState):
    name = 'admitted'


class Rejected(ThesisState):
    name = 'rejected'


class Expired(ThesisState):
    name = 'expired'


STATES = {cls.name: cls for cls in (Draft, SupervisorReview, SupervisorChecked, Revision, Checks, ChecksDone, Admitted, Rejected, Expired)}


def state_for(status):
    return STATES[status]()
