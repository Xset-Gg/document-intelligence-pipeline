"""Regenerate the sample documents in sample_data/.

Usage (from the project root):  python scripts/generate_samples.py
Requires the backend dependencies (pymupdf, python-docx).
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import docx
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sample_data"

NDA_TEXT = """MUTUAL NON-DISCLOSURE AGREEMENT

This Mutual Non-Disclosure Agreement (the "Agreement") is entered into as of March 3, 2025 (the "Effective Date") by and between Acme Corp ("Acme") and Globex Holdings Inc. ("Globex").

1. Confidential Information. Each party may act as the disclosing party or the receiving party. Confidential information includes technical data, product roadmaps, pricing and customer lists disclosed by either party.

2. Confidentiality Obligations. The receiving party shall keep all confidential information strictly confidential and shall not disclose it to any third party without prior written consent. The receiving party shall use the confidential information solely for the Purpose.

3. Term. This Agreement shall remain in effect for a term of two (2) years from the Effective Date. Confidentiality obligations survive for five (5) years after expiration.

4. Non-Solicitation. During the term and for twelve (12) months thereafter, neither party shall solicit any employee of the other party for employment.

5. Return or Destruction. Upon written request, the receiving party shall return or destroy all confidential information within thirty (30) days of the request.

6. Governing Law. This Agreement shall be governed by the laws of the State of Delaware, without regard to its conflict of laws principles.

7. Notice. Any notice under this Agreement shall be given in writing at least thirty (30) days prior written notice to the addresses below. Legal contact: legal@acme.example.

Acme Corp
By: Jordan Reyes
Date: March 3, 2025

Globex Holdings Inc.
By: Priya Natarajan
Date: March 3, 2025
"""

LICENSE_TEXT = """SOFTWARE LICENSE AGREEMENT

This Software License Agreement is made and entered into on January 15, 2026 between Northwind Analytics LLC, a Delaware limited liability company ("Licensor"), and Contoso Retail Group ("Licensee").

1. License Grant. Licensor hereby grants to Licensee a non-exclusive, non-transferable, royalty-free license to install and use the Licensed Product for Licensee's internal business purposes during the Initial Term.

2. Fees. Licensee shall pay an annual subscription fee of USD 48,000.00 payable within 30 days of invoice. Late payments accrue interest at 1.5% per month.

3. Warranty. Licensor warrants that the Licensed Product will perform materially in accordance with the documentation for a period of ninety (90) days from delivery.

4. Intellectual Property. All intellectual property rights in the Licensed Product remain with Licensor. Licensee hereby assigns to Licensor any improvements Licensee makes to the Licensed Product.

5. Limitation of Liability. Licensor's total aggregate liability under this Agreement shall not exceed the fees paid in the twelve (12) months preceding the claim. In no event shall either party be liable for consequential damages.

6. Indemnification. Licensor shall defend and indemnify Licensee against third-party claims alleging that the Licensed Product infringes a patent or copyright.

7. Termination for Convenience. Either party may terminate this Agreement for convenience upon ninety (90) days prior written notice.

8. Audit Rights. Licensee may audit Licensor's records relating to the Licensed Product once per calendar year on reasonable notice.

9. Term and Renewal. The Initial Term is three (3) years from the Effective Date. This Agreement will automatically renew for successive one (1) year periods unless either party gives notice of non-renewal.

10. Dispute Resolution. Any dispute shall be resolved by binding arbitration seated in New York. This Agreement is governed by the laws of the State of New York.

Northwind Analytics LLC
Name: Marcus Hale

Contoso Retail Group
Name: Elena Varga
"""

MSA_PARAGRAPHS = [
    "MASTER SERVICES AGREEMENT",
    "This Master Services Agreement is dated 1 June 2025 and is between Fabrikam Logistics Ltd (\"Provider\") and Litware Manufacturing GmbH (\"Client\").",
    "1. Services. Provider shall perform the services described in each Statement of Work. Provider shall meet the service levels set out in Schedule B and deliver all Deliverables on schedule.",
    "2. Fees and Payment. Client shall pay Provider the fees set out in each Statement of Work. The minimum annual commitment is USD 250,000. Invoices are payable within 45 days.",
    "3. Limitation of Liability. The aggregate liability of each party shall not exceed the total fees paid under this Agreement in the preceding twelve months.",
    "4. Insurance. Provider shall maintain commercial general liability insurance with coverage of not less than USD 2,000,000 per occurrence throughout the term.",
    "5. Assignment. Neither party may assign this Agreement without the prior written consent of the other party, except in connection with a Change of Control.",
    "6. Term. The initial term is two years from the Effective Date and renews automatically for one year periods unless terminated on ninety (90) days written notice.",
    "7. Governing Law. This Agreement shall be governed by the laws of England and Wales. Disputes shall be submitted to the exclusive jurisdiction of the courts of London.",
    "Fabrikam Logistics Ltd    Name: Rachel Okafor",
    "Litware Manufacturing GmbH    Name: Lukas Brandt",
]

LEASE_LINES = [
    "COMMERCIAL LEASE AGREEMENT",
    "This Lease Agreement is made as of 1 February 2026 between Sunrise Property Holdings LLC (the Landlord) and Blue Harbor Cafe Inc. (the Tenant) for the Premises at 118 Harbor Street.",
    "Lease Term. The lease term is five (5) years commencing on the Effective Date and expiring on 31 January 2031 unless renewed.",
    "Rent. Tenant shall pay monthly base rent of $6,500.00 due on the first day of each month. The security deposit equals $13,000.",
    "Notice. Either party may terminate this lease upon one hundred eighty (180) days prior written notice.",
    "Permitted Use. The Premises shall be used solely as a restaurant and café. Tenant shall not assign or sublet the Premises without Landlord's prior written consent.",
    "Insurance. Tenant shall maintain general liability insurance covering the Premises with limits of not less than $1,000,000.",
    "Governing Law. This Lease is governed by the laws of the State of California.",
    "Landlord: Sunrise Property Holdings LLC    Name: Dana Whitfield",
    "Tenant: Blue Harbor Cafe Inc.    Name: Omar Haddad",
]

VENDOR_CSV = """vendor,contract_type,effective_date,expiration_date,annual_value_usd,auto_renew,owner_email
Acme Corp,Non-Disclosure Agreement,2025-03-03,2027-03-03,0,no,legal@acme.example
Northwind Analytics LLC,Software License,2026-01-15,2029-01-14,48000,yes,procurement@contoso.example
Fabrikam Logistics Ltd,Master Services Agreement,2025-06-01,2027-05-31,250000,yes,ops@contoso.example
Sunrise Property Holdings LLC,Lease Agreement,2026-02-01,2031-01-31,78000,no,facilities@contoso.example
Blue Harbor Cafe Inc.,Lease Agreement,2024-09-01,2026-08-31,42000,yes,
"""


def build_docx(path: Path) -> None:
    document = docx.Document()
    document.add_heading(MSA_PARAGRAPHS[0], level=1)
    for paragraph in MSA_PARAGRAPHS[1:]:
        document.add_paragraph(paragraph)
    table = document.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    for cell, label in zip(table.rows[0].cells, ("Schedule", "Service", "Response time")):
        cell.text = label
    row = table.add_row().cells
    row[0].text, row[1].text, row[2].text = "B", "Tier 1 support", "4 hours"
    document.save(str(path))


def build_pdf(path: Path) -> None:
    pdf = pymupdf.open()
    page = pdf.new_page()
    y = 72
    for line in LEASE_LINES:
        if y > 760:
            page = pdf.new_page()
            y = 72
        for piece in textwrap.wrap(line, width=95) or [""]:
            page.insert_text((60, y), piece, fontsize=10, fontname="helv")
            y += 15
        y += 6
    pdf.save(str(path))
    pdf.close()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "nda_acme_globex.txt").write_text(NDA_TEXT, encoding="utf-8")
    (OUT / "software_license_northwind.txt").write_text(LICENSE_TEXT, encoding="utf-8")
    (OUT / "vendor_register.csv").write_text(VENDOR_CSV, encoding="utf-8")
    build_docx(OUT / "msa_fabrikam_litware.docx")
    build_pdf(OUT / "lease_harbor_cafe.pdf")
    print(f"Sample documents written to {OUT}")


if __name__ == "__main__":
    main()
