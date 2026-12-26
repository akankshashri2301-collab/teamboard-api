from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import KBEntry


class RegisterSerializer(serializers.Serializer):
    # There is no `role` field, so a role sent by the client is ignored.
    username = serializers.CharField(
        max_length=150,
        validators=[
            User.username_validator,
            UniqueValidator(
                queryset=User.objects.all(),
                message='A user with that username already exists.',
            ),
        ],
    )
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, validators=[validate_password]
    )
    company_name = serializers.CharField(max_length=255)
    email = serializers.EmailField(max_length=254)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class KBQuerySerializer(serializers.Serializer):
    # Missing or blank gives a 400. 255 matches QueryLog.search_term.
    search = serializers.CharField(max_length=255)


class KBEntrySerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)  # the brief shows id as a string

    class Meta:
        model = KBEntry
        fields = ['id', 'question', 'answer', 'category']
