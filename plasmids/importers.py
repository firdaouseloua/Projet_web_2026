import csv
import hashlib

from Bio import SeqIO
from pathlib import Path
from django.core.files import File


from .models import (CampaignTemplate, Collection, CollectionPlasmid,
                     CorrespondenceEntry, CorrespondenceTable, Plasmid)

def read_correspondence(filepath):
    """
    Read correspondence csv file
    Input : Filepath to the csv file
    Output : A dictionnary of Id: (name, type) for every entry
    """
    with open(filepath, newline="") as file:
        table = [row for row in csv.reader(file, delimiter=";")]
        table=table[1:]
    return {e[0].strip(): (e[1].strip() if len(e) > 1 else "", e[2].strip() if len(e) > 2 else "") for e in table}
        
def import_correspondence(filepath):
    """
    Import the correspondence file inside the database
    Input : the correspondence file
    Output : Import the table in the database and outputs the table
    """
    path = Path(filepath)
    mapping = read_correspondence(path)
    table, created = CorrespondenceTable.objects.get_or_create(name=path.stem, owner=None, defaults={"is_public": True})
    if created:
        #entry_list = [CorrespondenceEntry(table=table, identifier=i, name=n, plasmid_type=t) for i, (n,t) in mapping.items()]
        CorrespondenceEntry.objects.bulk_create(CorrespondenceEntry(table=table, identifier=i, name=n, plasmid_type=t) for i, (n,t) in mapping.items())
    return mapping

def read_genbank(filepath):
    """
    Read a GenBank file with Biopython
    Input : Filepath to a .gb file
    Output : Dictionnary with plasmid (Id, name, Seq)
    """
    record = SeqIO.read(filepath, "genbank")
    
    plasmid_data = {
        "identifier": Path(filepath).stem,  
        "name": record.name,
        "sequence": str(record.seq),
        "genbank": Path(filepath).read_text(encoding="utf-8"),
    }
    return plasmid_data
    
def read_collection(folder_path):
    """
    Import a collection GenBank files
    Input : A folder with multiple .gb files
    Output : A list of dictionnary for each plasmids
    """   
    plasmids = []
    for filepath  in sorted(Path(folder_path).glob("*.gb")):
        plasmid_data = read_genbank(filepath)
        plasmids.append(plasmid_data)
    return plasmids

def import_collection(folder_path, name, mapper=None, owner=None, is_public=True):
    """
    reads through a folder of genbank file to create a collection of plasmids and making it public by default
    """
    mapper = mapper or {}
    collection, _ = Collection.objects.get_or_create(name=name, owner=owner, defaults={"is_public": is_public})
    plasmid_collection = read_collection(folder_path)
    for plasmid in plasmid_collection:
        id, real_name, seq = plasmid["identifier"], plasmid["name"], str(plasmid["sequence"]).upper()
        mapped_name, ptype = mapper.get(id, ("", ""))
        final_name = mapped_name or real_name or id
        #new_plasmid, _ = Plasmid.objects.get_or_create(identifier=id, sequence=seq, defaults={"name": final_name, "plasmid_type": ptype})
        new_plasmid, _ = Plasmid.objects.update_or_create(identifier=id, sequence=seq, defaults={"name": final_name, "plasmid_type": ptype, "genbank": plasmid["genbank"]})
        CollectionPlasmid.objects.get_or_create(collection=collection, plasmid=new_plasmid, defaults={"filename": plasmid["identifier"]})
    return collection

def import_template(filepath):
    """
    import a template file as a CampaignTemplate making it public by default
    """
    path = Path(filepath)
    template, created = CampaignTemplate.objects.get_or_create(name=path.stem, owner=None, defaults={"is_public": True})
    if created:
        with path.open("rb") as temp:
            template.file.save(path.name, File(temp), save=True)
    return template