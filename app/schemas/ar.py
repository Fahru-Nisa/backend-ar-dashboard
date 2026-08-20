"""
Request & Response schemas for AR data and SharePoint endpoints.
"""
from typing import List, Optional
from pydantic import BaseModel


class SharePointFetchRequest(BaseModel):
    url: str
    token: Optional[str] = None  # Microsoft Bearer token (optional for private files)


class SharePointFetchResponse(BaseModel):
    success: bool
    message: str
    count: Optional[int] = None
    auth_method: Optional[str] = None
    items: Optional[List[dict]] = None
    fetched_at: Optional[str] = None
