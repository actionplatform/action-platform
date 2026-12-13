from app.core.auth import passwords
from tests.route_cache import share_route_building

passwords.N = 1024
share_route_building()
