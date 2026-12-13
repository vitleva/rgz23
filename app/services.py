from uuid import uuid4

from sqlalchemy import func, select

from app.exceptions import EntityNotFound, Forbidden
from app.models import History, Thesis, utcnow
from app.states import state_for


def get_thesis(db, thesis_id, lock=False):
    query = select(Thesis).where(Thesis.id == thesis_id)
    if lock:
        query = query.with_for_update()
    thesis = db.scalar(query)
    if thesis is None:
        raise EntityNotFound()
    return thesis


def add_history(db, thesis, action, before, role, actor, comment):
    db.add(History(thesis_id=thesis.id, action=action, from_status=before,
                   to_status=thesis.status, actor_role=role, actor=actor, comment=comment))


def create_thesis(db, data, role, actor):
    if role != 'student':
        raise Forbidden()
    uid = uuid4()
    thesis = Thesis(id=uid, number='VKR-' + uid.hex[:12].upper(), status='draft', **data.model_dump())
    db.add(thesis)
    db.flush()
    add_history(db, thesis, 'create', None, role, actor, '')
    return thesis


def execute_action(db, thesis_id, action, data, role, actor):
    # Блокируем строку до COMMIT/ROLLBACK, чтобы две параллельные ветви
    # не перезаписали результаты друг друга.
    thesis = get_thesis(db, thesis_id, lock=True)
    before = thesis.status
    new_state = state_for(before).execute(thesis, action, role, data)
    thesis.status = new_state.name
    thesis.updated_at = utcnow()
    add_history(db, thesis, action, before, role, actor, data.comment)
    return thesis


def list_theses(db, statuses, created_from, created_to, group_name, limit, offset):
    conditions = []
    if statuses:
        conditions.append(Thesis.status.in_(statuses))
    if created_from is not None:
        conditions.append(Thesis.created_at >= created_from)
    if created_to is not None:
        conditions.append(Thesis.created_at <= created_to)
    if group_name is not None:
        conditions.append(Thesis.group_name == group_name)
    total = db.scalar(select(func.count()).select_from(Thesis).where(*conditions))
    items = db.scalars(select(Thesis).where(*conditions).order_by(Thesis.created_at.desc(), Thesis.id.desc()).limit(limit).offset(offset)).all()
    return {'items': list(items), 'total': total}


def get_history(db, thesis_id):
    get_thesis(db, thesis_id)
    return list(db.scalars(select(History).where(History.thesis_id == thesis_id).order_by(History.id)).all())
