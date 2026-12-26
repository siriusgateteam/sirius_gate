from fastapi import APIRouter

from ..dependencies import OrganizerDependency
from ..schemas import TaskFamilyCatalogResponse
from ..task_support.catalog import describe
from ..tasks import FAMILIES
from ..tasks.balance_lab.common import FAMILY_KEY as LEGACY_BALANCE
from ..tasks.balance_lab.themes import SEAL

router = APIRouter()


@router.get('/task-families', response_model=TaskFamilyCatalogResponse)
def list_task_families(_organizer: OrganizerDependency) -> TaskFamilyCatalogResponse:
    """Task families implemented in the platform and available to the organizer."""

    available = frozenset(FAMILIES)
    replaced = {LEGACY_BALANCE, SEAL}
    return TaskFamilyCatalogResponse(items=[
        describe(family, available) for key, family in FAMILIES.items() if key not in replaced
    ])
