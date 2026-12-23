class ApplicationError(Exception):
    pass


class DomainError(ApplicationError):
    pass


class InfrastructureError(ApplicationError):
    pass


class ExpenseNotFoundError(DomainError):
    pass


class GoalNotFoundError(DomainError):
    pass


class DuplicateEmailError(DomainError):
    pass


class InvalidCredentialsError(DomainError):
    pass


class InvalidGoalPriorityError(DomainError):
    pass


class DatabaseUnavailableError(InfrastructureError):
    pass


class AIProviderError(InfrastructureError):
    pass


class AIProviderUnavailableError(InfrastructureError):
    pass


class AIProviderTimeoutError(InfrastructureError):
    pass

class InvalidAccessTokenError(ApplicationError):
    pass


class AuthenticatedUserNotFoundError(InvalidAccessTokenError):
    pass


class FinancialGoalNotFoundError(GoalNotFoundError):
    pass