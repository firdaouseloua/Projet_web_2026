# PlaSSSmid

PlaSSSmid is a web application for working with plasmids and simulating cloning campaigns. It was developed as part of our M2 BIBS-IA web project. We use Django for the website and InSillyClo for the cloning simulations.

## Team members

- Firdaous ELOUADI
- Klervi INIZAN
- Franck PAN
- Eloïse DUBOIS-DELALOGE

## Project repository

https://github.com/firdaouseloua/Projet_web_2026

## Installation and launch

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/firdaouseloua/Projet_web_2026.git
cd Projet_web_2026
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If the installation fails because of missing system dependencies on Ubuntu or WSL, try installing these packages before running `pip install` again:

```bash
sudo apt update
sudo apt install -y libcairo2-dev python3-dev
```

Set up the database and import the public collections:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py init_public_collections
```

To generate additional data for testing the application with a larger database:

```bash
python manage.py generate_test_data
```

Start the website:

```bash
python manage.py runserver
```

Once the Django server is running, open
[PlaSSSmid](http://127.0.0.1:8000/) in your browser.

To run the Django tests:

```bash
python manage.py test -v 1
```

## GitHub issues

We use GitHub issues to split the work, assign tasks and keep track of our progress. The main objectives are grouped by priority using the project labels `Global Project`, `Priorité MAX`, `SOFT` and `MINIMAL`.

Filter the issues by `Global Project` to see the progress of the overall project.

## Main objectives (Priority 1)

- User registration, login and logout.
- Database for plasmids, collections and campaign templates.
- Import the public pYTK and pYS collections and a template.
- Generate 1,000 collections and 300 templates for load testing.
- Browse and download public collections and templates.
- Simulate cloning campaigns with InSillyClo.
- Search for plasmids using several criteria combined with AND.
- Display plasmid details and raw DNA sequences.
- Export simulation data and generated plasmids.
- Security, interface, documentation and tests.

## Secondary objectives (Priority 2)

- Save private collections for later use.
- Save files mapping plasmid identifiers to part names.
- Select an existing collection when running a simulation.
- Add optional simulation parameters (enzymes, concentrations and primers) once the basic simulation works.

## Optional objectives (Priority 3)

- Team management, team leaders and advanced sharing.
- Plasmid publication and validation workflow.
- Create and edit templates directly in the browser.
- Interactive sequence editor with clickable annotations.
- Sequence similarity search.
- Integration with external biological databases.
- Additional administrator permissions beyond the basic Django mechanisms.

## Division of work

### Plasmids, collections and database : Franck

Django app: `plasmids`

- Design the `Plasmid` and `Collection` models and their relationships.
- Import GenBank files from the pYTK and pYS collections.
- Create the command for initializing public collections.
- Display collections and their plasmids.
- Handle collection downloads and private collection storage.
- Test duplicate entries and larger datasets.

### Campaign simulation : Firdaous

Django app: `campaigns`

- Study the InSillyClo commands and examples provided in `data_web.zip`.
- Build the campaign simulation form.
- Accept a filled Excel template, GenBank files and a correspondence CSV.
- Call InSillyClo from Python without reimplementing its biological calculations.
- Handle simulation results and errors, and provide file downloads.
- Add optional dilution, concentration, restriction enzyme and PCR settings.
- Allow users to run simulations using an existing collection.
- Explain simulation inputs and results in Steps 3 and 4 of the website tutorial.

Both Simple Assembly and Typed Assembly were tested through the website. The Campaigns app currently has 82 automated tests, with 7 additional tests for its tutorial pages (4 December 2026).

[Campaigns documentation](docs/campaigns.md)

### Plasmid search and biological information : Eloïse

Django app: `search`

- Build a search form with several criteria.
- Search by name, sequence motif, plasmid type and restriction sites.
- Combine filters using AND.
- Add a results page with pagination.
- Create a detailed plasmid page showing its sequence and information.
- Test the search with a large number of collections.

### Accounts, interface and integration : Klervi

Django app: `accounts`

- Implement registration, login and logout.
- Use email addresses for authentication.
- Control access to private pages.
- Design the website theme and navigation.
- Create the home and dashboard pages.
- Prepare the shared HTML templates.
- Check the integration of the different apps and document how to launch the project.
