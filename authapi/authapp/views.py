from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework import status

from .serializers import SignupSerializer
from .utils import build_response

class SignupView(APIView):
    def post(self, request):
        email = request.data.get('email')
        if User.objects.filter(email=email).exists():
            return build_response(
                message="Email already in use",
                status=False,
                status_code=400,
                http_status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = SignupSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token, _ = Token.objects.get_or_create(user=user)
            return build_response(
                message="Signup successful",
                status=True,
                status_code=201,
                response={"token": token.key},
                http_status_code=status.HTTP_201_CREATED
            )
        return build_response(
            message="Invalid input",
            status=False,
            status_code=400,
            response=serializer.errors,
            http_status_code=status.HTTP_400_BAD_REQUEST
        )

class LoginView(APIView):
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return build_response(
                message="Invalid email",
                status=False,
                status_code=404,
                http_status_code=status.HTTP_404_NOT_FOUND
            )

        user = authenticate(username=user.username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return build_response(
                message="Login successful",
                status=True,
                status_code=200,
                response={"token": token.key},
                http_status_code=status.HTTP_200_OK
            )
        return build_response(
            message="Incorrect password",
            status=False,
            status_code=400,
            http_status_code=status.HTTP_400_BAD_REQUEST
        )