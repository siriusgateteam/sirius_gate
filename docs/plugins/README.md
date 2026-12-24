# Плагины SiriusGate Toolkit

В этом каталоге собрана документация и отчёты приёмки подключаемых однофайловых плагинов для среды SiriusGate Toolkit (`TOOLKIT_VERSION = 1.0`).

## Плагин `beacon_geometry` («Оптимальное покрытие маяками»)

- **Файл плагина (один самодостаточный файл Python):** [`backend/plugins/beacon_geometry.py`](../../backend/plugins/beacon_geometry.py)
- **Документация пользователя:** [`beacon_geometry_user_guide.md`](./beacon_geometry_user_guide.md)
- **Документация разработчика:** [`beacon_geometry_developer_guide.md`](./beacon_geometry_developer_guide.md)
- **Отчёт автоматической проверки (Markdown):** [`beacon_geometry_verification_report.md`](./beacon_geometry_verification_report.md)
- **Отчёт автоматической проверки (JSON):** [`beacon_geometry_verification_report.json`](./beacon_geometry_verification_report.json)

## Быстрая проверка

```bash
cd backend
.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py --seeds 5
.venv/bin/python -m pytest tests/test_toolkit_plugins.py
```
