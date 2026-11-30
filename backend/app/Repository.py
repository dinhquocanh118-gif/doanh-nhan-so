"""
FILE QUY ĐỊNH KHI GET,SAVE THÌ CẦN CÁI GÌ

"""
from typing import Protocol

from .Class import Organization, Profile

class ProfileRepository(Protocol):
    def get(self, profile_id: str) -> Profile | None: 
        ...

    def save(self, profile: Profile) -> None: 
        ...

class OrganizationRepository(Protocol):
    def get(self, org_id: str) -> Organization | None: 
        ...

    def save(self, org: Organization) -> None: 
        ...

def get_by_share_id(self, share_id: str) -> Profile | None: ...