from decimal import Decimal
from math import asin, cos, radians, sin, sqrt

from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .models import FoodServiceArea


def pickup_coordinates(data):
    latitude = data.get('pickup_latitude')
    longitude = data.get('pickup_longitude')

    missing_latitude = latitude is None or latitude == ''
    missing_longitude = longitude is None or longitude == ''

    if missing_latitude and missing_longitude:
        return {
            'pickup_latitude': None,
            'pickup_longitude': None,
        }

    if missing_latitude or missing_longitude:
        raise ValidationError(
            'Both pickup coordinates are required.'
        )

    latitude_field = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
        min_value=Decimal('-90'),
        max_value=Decimal('90'),
    )

    longitude_field = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
        min_value=Decimal('-180'),
        max_value=Decimal('180'),
    )

    return {
        'pickup_latitude': latitude_field.run_validation(latitude),
        'pickup_longitude': longitude_field.run_validation(longitude),
    }


def distance_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = [
        radians(float(value))
        for value in (lat1, lon1, lat2, lon2)
    ]

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2 +
        cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    return 6371.0088 * 2 * asin(sqrt(min(1.0, max(0.0, a))))


def areas_for_listing(listing):
    if (
        listing.pickup_latitude is None or
        listing.pickup_longitude is None
    ):
        return []

    if not listing.ngo.full_access:
        return []

    areas = FoodServiceArea.objects.filter(
        ngo=listing.ngo,
        active=True,
    ).order_by('pk')

    return [
        area for area in areas
        if distance_km(
            listing.pickup_latitude,
            listing.pickup_longitude,
            area.center_latitude,
            area.center_longitude,
        ) <= float(area.radius_km)
    ]
