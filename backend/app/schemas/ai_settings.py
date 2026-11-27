from pydantic import BaseModel


class ProviderSettingIn(BaseModel):
    enabled: bool | None = None
    preferred_model: str | None = None


class RoutingIn(BaseModel):
    task: str
    provider_name: str | None  # None => auto (registry preference order)
