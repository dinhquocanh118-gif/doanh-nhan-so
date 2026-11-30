"""
FILE QUY ĐỊNH KHI GET,SAVE THÌ CẦN CÁI GÌ

"""
from typing import Protocol

from .Class import Profile

class ProfileRepository(Protocol):
    def get(self, profile_id: str) -> Profile | None: 
        ...

    def save(self, profile: Profile) -> None: 
        ...