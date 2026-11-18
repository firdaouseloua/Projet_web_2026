from Bio import SeqIO
from pathlib import Path

def read_genbank(filepath):
    # Read a GenBank file with Biopython
    record = SeqIO.read(filepath, "genbank")
    
    
    # Extract relevant information from plasmid record
    plasmid_data = {
        "identifier": Path(filepath).stem,  # Use the filename (without extension) as the identifier
        "name": record.name,
        "sequence": str(record.seq),
        
    }
    return plasmid_data
    
def read_collection(folder_path):
    # a list containing all plasmids
    plasmids = []
    # Iterate through all GenBank files in the folder
    for filepath  in sorted(Path(folder_path).glob("*.gb")):
        plasmid_data = read_genbank(filepath)
        plasmids.append(plasmid_data)
    return plasmids