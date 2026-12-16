"""Authenticated beneficiary support, persisted in the mobile database."""
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .models import SupportComplaint
from .roles import mobile_role

CATEGORIES = ('Registration', 'Food assistance', 'Healthcare', 'Laboratory', 'Account access', 'Other')

class ComplaintSerializer(serializers.ModelSerializer):
    category = serializers.ChoiceField(choices=CATEGORIES)
    subject = serializers.CharField(min_length=5, max_length=100)
    description = serializers.CharField(min_length=15, max_length=1200)
    class Meta:
        model = SupportComplaint
        fields = ('reference', 'category', 'subject', 'description', 'service_reference', 'status', 'admin_response', 'created_at')
        read_only_fields = ('reference', 'status', 'admin_response', 'created_at')

class Complaints(APIView):
    def check_permissions(self, request):
        super().check_permissions(request)
        if mobile_role(request.user) != 'beneficiary':
            raise PermissionDenied('Beneficiary access required.')

    def get(self, request):
        rows = SupportComplaint.objects.filter(user=request.user).order_by('-created_at', '-reference')[:100]
        return Response({'complaints': ComplaintSerializer(rows, many=True).data})

    def post(self, request):
        form = ComplaintSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        form.save(user=request.user)
        return Response(form.data, status=201)
