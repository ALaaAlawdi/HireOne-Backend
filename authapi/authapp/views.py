from django.shortcuts import render
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import SignupSerializer

class SignupView(APIView):
    def post(self, request):
        email = request.data.get('email')
        if User.objects.filter(email=email).exists():
            return Response({
                "message": "Email already in use",
                "status": False,
                "status_code": 400,
                "response": None
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = SignupSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                "message": "Signup successful",
                "status": True,
                "status_code": 201,
                "response": {"token": token.key}
            }, status=status.HTTP_201_CREATED)
        return Response({
            "message": "Invalid input",
            "status": False,
            "status_code": 400,
            "response": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

class LoginView(APIView):
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({
                "message": "Invalid email",
                "status": False,
                "status_code": 404,
                "response": None
            }, status=status.HTTP_404_NOT_FOUND)

        user = authenticate(username=user.username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                "message": "Login successful",
                "status": True,
                "status_code": 200,
                "response": {"token": token.key}
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                "message": "Incorrect password",
                "status": False,
                "status_code": 400,
                "response": None
            }, status=status.HTTP_400_BAD_REQUEST)
