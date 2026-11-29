"""diagnostics context: quality-improvement reports sent by the apps (ADR-0109).

An app whose user opted in to the quality improvement mode sends recent logs, its build and the
device profile. They are stored per tenant, shown on the admin screen, read by machines (Claude)
for analysis, and deleted after the retention period.
"""
