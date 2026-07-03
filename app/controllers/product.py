"""Product controller.

Extends the base controller with a custom `status` handler. Controllers only
parse/validate/delegate/respond — no business logic.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.dtos.product import ProductDTO, ProductStatus, ProductStatusDTO
from app.framework import Controller
from app.lib.requester import Requester
from app.lib.response import ServerResponse
from app.messages import Messages
from app.services.product import ProductService, product_service


class ProductController(Controller[ProductDTO, ProductService]):
    async def status(self, session: AsyncSession, requester: Requester, id: str, body: dict) -> dict:
        data = self.validate_dto(ProductStatusDTO, body)
        result = await self.service.status(session, id, int(data.status), requester)
        action = ProductStatus.action(int(data.status))
        return ServerResponse.success(self._msg(Messages.STATUS, action=action), result)


product_controller = ProductController(product_service, ProductDTO)
