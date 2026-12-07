from typing import Any

import enka
from enka.clients.cache import BaseTTLCache
from enka.constants.common import DEFAULT_TIMEOUT
from enka.enums.hsr import Language



class Hoyo:
    
    class HSR:
        def __init__(self) -> None:
            pass

    class EnkaHSR(enka.HSRClient):

        def __init__(
                self, lang: Language | str = Language.ENGLISH, *, 
                headers: dict[str, Any] | None = None, 
                cache: BaseTTLCache | None = None, 
                use_enka_icons: bool = True, 
                timeout: int = DEFAULT_TIMEOUT
                ) -> None:
            super().__init__(lang, headers=headers, cache=cache, use_enka_icons=use_enka_icons, timeout=timeout)