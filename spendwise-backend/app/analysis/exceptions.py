from app.core.exceptions import DomainError


class FutureMonthAnalysisError(DomainError):
    pass


class MonthlyFinanceNotFoundError(DomainError):
    pass