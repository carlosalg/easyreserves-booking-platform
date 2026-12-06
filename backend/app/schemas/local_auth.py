from typing import Literal

from pydantic import BaseModel


class LocalLoginIn(BaseModel):
    """Selección de una identidad predefinida de desarrollo.

    No acepta rol ni identificador libre: la identidad debe existir en el
    catálogo local del backend.
    """

    identity: Literal["client", "company", "admin"]
