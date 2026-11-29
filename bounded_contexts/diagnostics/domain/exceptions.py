class DiagnosticsError(Exception):
    """Base of the diagnostics context's domain exceptions. ``code`` is a stable key returned to the UI."""

    code = "diagnostics_error"


class DiagnosticReportNotFoundError(DiagnosticsError):
    """No such report. **Reports of other tenants are also reported as missing** (don't leak that they exist)."""

    code = "diagnostic_report_not_found"
