from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from authapp.utils import build_response
from authapp.models import (
    Plans,
    UserPlans,
    PlanNames,
    DurationChoices,
)
from authapp.admin_permissions import admin_required_class_view
from authapp.logger import setup_logger

logger = setup_logger(__name__)


class PublicPlansView(APIView):
    permission_classes = []  # Public or Token-based
    authentication_classes = []

    def get(self, request):
        try:
            plans = Plans.objects.all().order_by("id")

            data = [
                {
                    "id": pl.id,
                    "name": pl.name,
                    "description": pl.description,
                    "price": pl.price,
                    "duration": pl.duration,
                }
                for pl in plans
            ]

            return build_response(
                message="Plans fetched successfully",
                status=True,
                status_code=200,
                response=data,
                http_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return build_response(
                message=f"Failed to fetch plans: {str(e)}",
                status=False,
                status_code=500,
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# Create a plan filled by admin
@admin_required_class_view('manage_plans')
class AddPlanView(APIView):
    """
    Admin API to create a new plan.
    """

    def post(self, request):
        """
        Expects JSON:
        {
            "name": "Premium",
            "description": "Full access",
            "price": 49.99
        }
        """

        name = request.data.get("name")
        description = request.data.get("description")
        price = request.data.get("price")
        duration = request.data.get("duration")

        if not name or not description or price is None:
            return build_response(
                message="All fields (name, description, price) are required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        valid_durations = [choice[0] for choice in DurationChoices.choices]

        if duration not in valid_durations:
            return build_response(
                message=f"Invalid duration. Use one of: {valid_durations}",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Duplicate name check
        if Plans.objects.filter(name__iexact=name).exists():
            return build_response(
                message=f"A plan with the name '{name}' already exists.",
                status=False,
                status_code=409,  # Conflict
                http_status_code=status.HTTP_409_CONFLICT,
            )

        try:
            plan = Plans.objects.create(
                name=name,
                description=description,
                price=price,
                duration=duration
            )

            response_data = {
                "name": plan.name,
                "description": plan.description,
                "price": str(plan.price),
                "duration": plan.duration,
            }

            return build_response(
                message="Plan created successfully",
                status=True,
                status_code=201,
                response=response_data,
                http_status_code=status.HTTP_201_CREATED,
            )

        except Exception as e:
            return build_response(
                message="Failed to create plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def delete(self, request):
        plan_id = request.data.get("plan_id")
        if not plan_id:
            return build_response(
                message="plan_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            plan = Plans.objects.get(id=plan_id)
            plan.delete()
            return build_response(
                message="Plan deleted successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return build_response(
                message="Failed to delete plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def put(self, request):
        """
        Edit an existing plan.
        JSON:
        {
            "plan_id": 1,
            "name": "Premium Plus",
            "description": "All features included",
            "price": 59.99,
            "duration": "1M"
        }
        """
        plan_id = request.data.get("plan_id")
        if not plan_id:
            return build_response(
                message="plan_id is required for update",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = Plans.objects.get(id=plan_id)
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        name = request.data.get("name", plan.name)
        description = request.data.get("description", plan.description)
        price = request.data.get("price", plan.price)
        duration = request.data.get("duration", plan.duration)

        valid_durations = [choice[0] for choice in DurationChoices.choices]
        if duration not in valid_durations:
            return build_response(
                message=f"Invalid duration. Use one of: {valid_durations}",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        plan.name = name
        plan.description = description
        plan.price = price
        plan.duration = duration
        plan.save()

        data = {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description,
            "price": str(plan.price),
            "duration": plan.duration,
        }
        return build_response(
            message="Plan updated successfully",
            status=True,
            status_code=200,
            response=data,
            http_status_code=status.HTTP_200_OK,
        )


class UserPlansSubscribingView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Subscribe the current user to a plan.
        Expects: { "plan_id": X }
        """
        user = request.user
        plan_id = request.data.get("plan_id")

        if not plan_id:
            return build_response(
                message="plan_id is required",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Check if plan exists
        try:
            plan = Plans.objects.get(id=plan_id)
        except Plans.DoesNotExist:
            return build_response(
                message="Plan not found",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Check if user already has an active plan
        try:
            user_plans = UserPlans.objects.filter(user=user, is_active=True).first()
        except UserPlans.DoesNotExist:
            return build_response(
                message="User dont have plans",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        if plan.name.lower() == PlanNames.BASIC.value.lower():
            used_free_before = UserPlans.objects.filter(
                user=user, plan__name__iexact=PlanNames.BASIC.value
            ).exists()

            if used_free_before:
                return build_response(
                    message="You have already used the free plan once.",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

        if plan.name.lower() == PlanNames.BASIC.value.lower():
            duration = timedelta(days=1)
        else:
            duration = timedelta(days=30)

        # User is going to Upgrade
        if user_plans:
            if user_plans.plan.name == PlanNames.PREMIUM.value:
                return build_response(
                    message="You are already on the highest plan",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )
            # Prevent Downgrade or same plan subscription
            plan_order = {
                PlanNames.BASIC.value: 1,
                PlanNames.STANDARD.value: 2,
                PlanNames.PREMIUM.value: 3,
            }

            current_order = plan_order[user_plans.plan.name]
            new_order = plan_order[plan.name]

            if new_order <= current_order:
                return build_response(
                    message="Cannot downgrade or subscribe to the same plan",
                    status=False,
                    status_code=400,
                    http_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Upgrade User's plan
            user_plans.plan = plan
            user_plans.start_date = timezone.now()
            user_plans.end_date = timezone.now() + duration
            user_plans.is_active = True
            user_plans.is_cancelled = False  # Reset cancellation on upgrade
            user_plans.save()

        # Create new subscription
        else:
            # Create new subscription if user had none
            user_plans = UserPlans.objects.create(
                user=user,
                plan=plan,
                start_date=timezone.now(),
                end_date=timezone.now() + duration,
                is_active=True,
                is_cancelled=False,
            )

        # Response data without duration
        response_data = {
            "user_id": user.id,
            "plan": {
                "id": plan.id,
                "name": plan.name,
                "description": plan.description,
                "price": str(plan.price),
            },
            "start_date": str(user_plans.start_date),
            "end_date": str(user_plans.end_date),
            "is_active": user_plans.is_active,
        }

        return build_response(
            message="Plan subscribed successfully",
            status=True,
            status_code=201,
            response=response_data,
            http_status_code=status.HTTP_201_CREATED,
        )

    def get(self, request):
        """
        Fetch the currently active plan for the logged-in user.
        """
        user = request.user

        # Get the active plan
        active_plan = UserPlans.objects.filter(user=user, is_active=True).first()
        if not active_plan or not active_plan.plan:
            return build_response(
                message="No active plan found for the user",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        # Prepare response
        response_data = {
            "user_id": user.id,
            "plan": {
                "id": active_plan.plan.id,
                "name": active_plan.plan.name,
                "description": active_plan.plan.description,
                "price": str(active_plan.plan.price),
            },
            "start_date": str(active_plan.start_date),
            "end_date": str(active_plan.end_date),
            "is_active": active_plan.is_active,
        }

        return build_response(
            message="Active plan fetched successfully",
            status=True,
            status_code=200,
            response=response_data,
            http_status_code=status.HTTP_200_OK,
        )

    def put(self, request):
        """
        Cancel the current user's active plan.
        """

        user = request.user

        # Get the active plan
        try:
            active_plan = UserPlans.objects.filter(user=user, is_active=True).first()
        except UserPlans.DoesNotExist:
            return build_response(
                message="No active plan found to cancel",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            # Cancel the plan
            active_plan.is_active = False
            active_plan.is_cancelled = True
            active_plan.save()

            return build_response(
                message="Active plan cancelled successfully",
                status=True,
                status_code=200,
                http_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return build_response(
                message="Failed to cancel the active plan",
                status=False,
                status_code=500,
                response={"error": str(e)},
                http_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


__all__ = [
    "PublicPlansView",
    "AddPlanView",
    "UserPlansSubscribingView",
]
