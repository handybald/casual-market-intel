"""M4-v2 Alternative C acquisition pipeline (methodology Appendix P4; M4-v2-D12-A).

Offline implementation of the frozen acquisition contract. Importing this package performs no I/O,
no network access and reads no credentials. Real execution is disabled without a separate, committed
acquisition authorization bound to the Stage-A identities (see `authorization`); none exists.
"""
