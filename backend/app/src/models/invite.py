from pydantic import BaseModel


class InviteVerifyRequest(BaseModel):
    code: str
    email: str


class InviteVerifyResponse(BaseModel):
    competition: str
