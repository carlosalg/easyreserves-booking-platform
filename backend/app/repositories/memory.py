from threading import RLock
from typing import Any, Iterable


class InMemoryStore:
    """Colección de diccionarios con una interfaz mínima de repositorio.

    No pretende sustituir una base de datos. Sirve para separar el acceso a los
    datos mientras se diseña la integración con DynamoDB. Las lecturas devuelven
    copias de la lista de elementos para que un recorrido no falle si otro
    hilo modifica la colección.
    """

    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}
        self._lock = RLock()

    def put(self, item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._items[item_id] = item
            return item

    def add(self, item: dict[str, Any]) -> dict[str, Any]:
        return self.put(item["id"], item)

    def get(self, item_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._items.get(item_id)

    def delete(self, item_id: str) -> bool:
        with self._lock:
            return self._items.pop(item_id, None) is not None

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items.values())

    def find(self, predicate) -> list[dict[str, Any]]:
        return [item for item in self.all() if predicate(item)]

    def first(self, predicate) -> dict[str, Any] | None:
        for item in self.all():
            if predicate(item):
                return item
        return None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)

    def extend(self, items: Iterable[dict[str, Any]]) -> None:
        for item in items:
            self.add(item)
