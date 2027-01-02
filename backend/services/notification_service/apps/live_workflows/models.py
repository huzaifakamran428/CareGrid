from django.db import models

from mobile_api.workflow_fields import user_field


class Notice(models.Model):
    recipient = user_field()
    text = models.CharField(max_length=300)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    listing = models.ForeignKey('food_live.FoodListing', null=True, blank=True,
                                on_delete=models.PROTECT, related_name='publication_notices')
    workflow_link = models.CharField(max_length=200, blank=True)
    push_due = models.DateTimeField(null=True, blank=True, db_index=True)
    push_attempts = models.PositiveIntegerField(default=0)
    pushed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['recipient', 'listing'], name='unique_publication_recipient')
        ]

    @property
    def link(self):
        from django.urls import reverse
        return f"{reverse('registration_account')}?section=food#offer-{self.listing_id}" if self.listing_id else self.workflow_link
