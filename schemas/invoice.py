from typing import Literal

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str | None = Field(None, description="Item description as printed")
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = Field(None, description="Line total as printed")


class ExtractedInvoice(BaseModel):
    """Lenient on purpose: the LLM may miss fields. schemas.validation reports problems."""

    invoice_number: str | None = Field(None, description="Invoice number or ID")
    vendor_name: str | None = Field(None, description="Seller / vendor company name")
    invoice_date: str | None = Field(None, description="Issue date as YYYY-MM-DD")
    due_date: str | None = Field(None, description="Payment due date as YYYY-MM-DD")
    gstin: str | None = Field(None, description="Vendor GSTIN, 15 characters")
    subtotal: float | None = Field(None, description="Amount before tax, plain number")
    tax_amount: float | None = Field(None, description="Total tax, plain number")
    total_amount: float | None = Field(None, description="Grand total, plain number")
    currency: str | None = Field(None, description="ISO code such as INR or USD, only if stated")
    line_items: list[LineItem] = Field(default_factory=list)


class Issue(BaseModel):
    field: str
    message: str
    severity: Literal["error", "warning"]
