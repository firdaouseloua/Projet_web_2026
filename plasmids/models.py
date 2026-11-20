from django.db import models
from django.conf import settings

class Plasmid(models.Model):
    identifier = models.CharField(max_length=255)  # plasmid identifier (e.g., pYTK045)
    name = models.CharField(max_length=255)
    sequence = models.TextField()  # plasmid nucleotide sequence
    plasmid_type = models.CharField(max_length=100, blank=True)   # plasmid type (e.g., vector, insert, etc.)
    
    # shows the name instead of the default "Plasmid object (1)" in the Django admin interface
    def __str__(self):
        return self.name

class Collection(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True) 
    is_public = models.BooleanField(default=False)  # precise whether the collection is public or private
    
    # user who created the collection, can be null if the collection is created by an anonymous user
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null = True, blank = True, related_name="collections")
    
    # many-to-many relationship with Plasmid through CollectionPlasmid
    plasmids = models.ManyToManyField(Plasmid, through= "CollectionPlasmid", related_name='entries')
    
    # shows the name instead of the default "Collection object (1)" in the Django admin interface
    def __str__(self):
        return self.name
    

# A table that links collections and plasmids, allowing for additional information (like filename) to be stored for each plasmid in a collection    
class CollectionPlasmid(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name="entries")
    plasmid = models.ForeignKey(Plasmid, on_delete=models.CASCADE)
    filename = models.CharField(max_length=255, blank=True)
    
    # shows the filename instead of the default "CollectionPlasmid object (1)" in the Django admin interface
    def __str__(self):
        return self.filename

    class Meta:
        #prevents from having the same plasmid in the same collection multiple times
        constraints = [
            models.UniqueConstraint(fields=['collection', 'plasmid'], name='unique_plasmid_per_collection')
        ]

class CorrespondenceTable(models.Model):
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="correspondence_tables")
    is_public = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "owner"], name="unique_correspondence_table_per_owner"),
                       models.UniqueConstraint(fields=["name"], condition=models.Q(owner__isnull=True), name="unique_public_correspondence_table_name")]

    def __str__(self):
        return self.name

class CorrespondenceEntry(models.Model):
    table = models.ForeignKey(CorrespondenceTable, on_delete=models.CASCADE, related_name="entries")
    identifier = models.CharField(max_length=255)
    name = models.CharField(max_length=255, blank=True, default="")
    plasmid_type = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["table", "identifier"], name="unique_identifier_per_table")]

    def __str__(self):
        return f"{self.identifier} ({self.name})"

class CampaignTemplate(models.Model):
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="campaign_templates")
    is_public = models.BooleanField(default=False)
    file = models.FileField(upload_to="templates/", blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "owner"], name="unique_campaign_template_per_owner"), 
                       models.UniqueConstraint(fields=["name"], condition=models.Q(owner__isnull=True), name="unique_public_campaign_template_name")]

    def __str__(self):
        return self.name