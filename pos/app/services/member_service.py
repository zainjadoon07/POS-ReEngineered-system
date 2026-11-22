"""Members and loyalty points (BR-03, BR-14). Legacy: MemberManager."""
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models import Member
from app.repositories import MemberRepository


class MemberService:
    def __init__(self, members: MemberRepository):
        self.members = members

    def list_members(self) -> list[Member]:
        return self.members.list_all()

    def get_member(self, member_id: str) -> Member:
        member = self.members.get((member_id or "").strip())
        if member is None:
            raise NotFoundError("Member ID is not valid")
        return member

    def add_member(self, member_id: str, name: str) -> Member:
        member_id = (member_id or "").strip()
        name = (name or "").strip()
        if not member_id:
            raise ValidationError("Member ID field is blank. Please input again")
        if self.members.get(member_id) is not None:
            raise BusinessRuleError(f"Member ID {member_id} already existed. Please input again")
        if not name:
            raise ValidationError("Member name field is blank. Please input again")
        # a new member has not bought anything yet (legacy: points = -1)
        return self.members.add(Member(id=member_id, name=name, loyalty_points=0,
                                       has_purchased=False))

    @staticmethod
    def apply_sale_points(member: Member, redeemed: int, earned: int) -> None:
        """Take off the redeemed points first, then add the earned ones,
        like legacy debitLoyaltyPoint() then creditLoyaltyPoint()."""
        if redeemed > member.loyalty_points:
            raise BusinessRuleError("Loyalty Point is not enough")
        member.loyalty_points = member.loyalty_points - redeemed + earned
        member.has_purchased = True
