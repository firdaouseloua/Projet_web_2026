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
    path = Path(filepath)
    mapping = read_correspondence(path)
    table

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