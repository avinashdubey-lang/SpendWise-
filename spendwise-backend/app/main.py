from app.core.config import get_settings
from app.core.logging import configure_logging
from app.factory import create_app, wrap_application


settings = get_settings()

configure_logging(settings)

app = create_app(settings)

application = wrap_application(app)