"""The live module's data access: one store on a session, composed of a part per table group."""

from sqlalchemy.orm import Session as DbSession

from app.modules.live.repositories.directory import DirectoryRows
from app.modules.live.repositories.events import EventRows
from app.modules.live.repositories.machines import MachineRows
from app.modules.live.repositories.routines import RoutineRows
from app.modules.live.repositories.settings import SettingRows
from app.modules.live.repositories.tasks import Reach, TaskRows


class LiveStore(
    DirectoryRows, EventRows, MachineRows, RoutineRows, SettingRows, TaskRows
):
    def __init__(self, db: DbSession) -> None:
        self.db = db


__all__ = ["LiveStore", "Reach"]
