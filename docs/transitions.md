# Модель состояний 

Ключевая сущность: выпускная квалификационная работа (ВКР), ресурс `/api/v1/theses`.
Внешняя роль `reviewer` (рецензент); внутренние: `student`, `supervisor`, `norm_controller`, `system`. Рецензент считается приглашённым специалистом вне университета 

## Состояния

| Код | Название | Описание |
|---|---|---|
| draft | Черновик | Работа зарегистрирована, но ещё не отправлена руководителю. |
| supervisor_review | У руководителя | Работа передана руководителю для проверки. |
| supervisor_checked | Решение руководителя | Руководитель зафиксировал положительный или отрицательный результат. |
| revision | На доработке | Студенту необходимо доработать и повторно отправить работу в течение 7 суток. |
| checks | Параллельные проверки | Выполняются нормоконтроль и рецензирование; возможен один уже полученный результат. |
| checks_done | Проверки завершены | Оба результата получены, система должна принять решение о допуске. |
| admitted | Допущена к защите | Оба результата положительные; учёт работы завершён успешно. |
| rejected | В допуске отказано | Хотя бы одна из двух проверок завершилась отрицательно. |
| expired | Срок истёк | Студент не завершил доработку в учебный срок. |

## Таблица переходов

`null` — результат отсутствует. `true`/`false` — положительный/отрицательный результат. В таблице norm = norm_passed, review = review_positive, supervisor = supervisor_approved. Для каждого record_* обязательно передать соответствующее булево поле в JSON. В последней колонке указан статус после выполнения действия.

| Текущее состояние | Действие | Роль | Условие | Новое состояние |
|---|---|---|---|---|
| — | create | student | Корректные обязательные поля | draft |
| draft | submit | student | Корректные изменения (если заданы); результаты сбрасываются | supervisor_review |
| supervisor_review | record_supervisor | supervisor | Передан supervisor_approved (true/false) | supervisor_checked |
| supervisor_checked | start_checks | system | supervisor = true | checks |
| supervisor_checked | return_for_revision | system | supervisor = false | revision |
| revision | submit | student | Корректные изменения (если заданы); результаты сбрасываются | supervisor_review |
| revision | expire | system | Граничный таймер 7 суток; срок имитируется вызовом | expired |
| checks | record_norm | norm_controller | norm = null, review = null; передан norm_passed | checks |
| checks | record_norm | norm_controller | norm = null, review ≠ null; передан norm_passed | checks_done |
| checks | record_review | reviewer | review = null, norm = null; передан review_positive | checks |
| checks | record_review | reviewer | review = null, norm ≠ null; передан review_positive | checks_done |
| checks_done | admit | system | norm = true и review = true | admitted |
| checks_done | reject | system | norm = false или review = false | rejected |

12 переходов между состояниями (13 строк с созданием). `submit` доступно из draft и revision. Три конечных класса не имеют разрешённых действий. Первый завершённый параллельный шаг сохраняет свой результат, но не меняет статус; второй сохраняет результат и переводит в checks_done. Повторный результат запрещён (422, если статус checks; после завершения — 409). GET actions учитывает только статус и роль, не условия.

## Связь с BPMN

| Элемент BPMN | Код действия / эффект |
|---|---|
| Зарегистрировать ВКР | create |
| Отправить ВКР руководителю | submit из draft |
| Зафиксировать решение руководителя | record_supervisor |
| ВКР согласована? | supervisor_approved = true / false |
| Вернуть ВКР на доработку | return_for_revision |
| Доработать и повторно отправить ВКР | submit из revision |
| Таймер 7 суток → Закрыть ВКР по сроку | expire |
| Запустить проверки | start_checks |
| Передать ВКР рецензенту | Логическая передача при start_checks; отдельная интеграция не реализуется |
| Зафиксировать результат нормоконтроля | record_norm |
| Принять результат рецензирования | record_review (вызов внешней роли через API) |
| AND-слияние | Последний из record_norm / record_review переводит в checks_done |
| Обе проверки положительные? | norm_passed и review_positive |
| Допустить ВКР к защите | admit |
| Отказать в допуске к защите | reject |

## Основные пути

* Успех: create → submit → record_supervisor(true) → start_checks → record_norm(true) и record_review(true) в любом порядке → admit.
* Доработка: create → submit → record_supervisor(false) → return_for_revision → submit → повторная проверка руководителем.
* Отказ: как основной путь, но хотя бы один результат проверки false → reject.
* Закрытие по сроку: create → submit → record_supervisor(false) → return_for_revision → expire.
