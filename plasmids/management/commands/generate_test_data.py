from django.core.management.base import BaseCommand, CommandError
from plasmids.models import CampaignTemplate, Collection, CollectionPlasmid, Plasmid
import random

class Command(BaseCommand):
    def handle(self, *args, **options):

        seed = random.Random(2004) 
        ncollection = 1000
        ntemplate = 300
        plasmid = list(Plasmid.objects.values_list("id", "identifier"))
        real_template = CampaignTemplate.objects.exclude(name__startswith="TEST-").first()

        if not plasmid or real_template is None:
            raise CommandError("No base template found, maybe run : python manage.py init_public_collections")

        nplasmid = len(plasmid)
        ## retire les anciens test s'ils existent
        Collection.objects.filter(name__startswith="TEST-").delete()
        CampaignTemplate.objects.filter(name__startswith="TEST-").delete()

        Collection.objects.bulk_create(Collection(name=f"TEST-collection-{i:04d}",
                                                  is_public = True,
                                                  description="Automatically generated Collection for test purposes, look up command: generate_test_data.")
                                       for i in range(ncollection))

        ids = list(Collection.objects.filter(name__startswith="TEST-").values_list("id", flat=True))
        collenction_plasmid = []

        for c_index in ids:
            for p_index, ident in seed.sample(plasmid, seed.randint(min(10, nplasmid), min(90, nplasmid))):
                collenction_plasmid.append(CollectionPlasmid(collection_id = c_index,
                                                             plasmid_id = p_index,
                                                             filename = f"{ident}.gb"))
        
        CollectionPlasmid.objects.bulk_create(collenction_plasmid, batch_size=5000)
        CampaignTemplate.objects.bulk_create(CampaignTemplate(name=f"TEST-template-{i:03d}",
                                                              is_public=True,
                                                              file=real_template.file.name,
                                                              template_name=real_template.template_name,
                                                              restriction_enzyme=real_template.restriction_enzyme,
                                                              separator=real_template.separator,
                                                              parts=real_template.parts,
                                                              output_plasmid_id=real_template.output_plasmid_id) for i in range(ntemplate))

        self.stdout.write(self.style.SUCCESS(f"{len(ids)} collection were generated\n"
                                             f"{len(collenction_plasmid)} link were applied\n"
                                             f"{ntemplate} templates were created\n"))



