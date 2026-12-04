# Campaigns documentation

## 1. What the module does

The `campaigns` app lets users run cloning simulations from the PlaSSSmid website instead of having to write InSillyClo commands themselves.

I used the Simple Assembly and Typed Assembly examples provided for the project to develop and test the integration. The biological calculations are still done by InSillyClo. My part was to prepare the inputs, pass them to the CLI, handle errors and make the output files available on the website.

## 2. File organization

| File | What it does |
|---|---|
| `campaigns/forms.py` | Defines the simulation form and validates the inputs. |
| `campaigns/views.py` | Receives the form, launches the simulation and handles the results. |
| `campaigns/runner.py` | Prepares the working directory and calls InSillyClo. |
| `campaigns/collection_utils.py` | Converts a database collection into a ZIP of GenBank files. |
| `campaigns/urls.py` | Defines the simulation, results and download URLs. |
| `campaigns/tests.py` | Tests the form, runner, errors and views. |
| `campaigns/test_collections.py` | Tests collection exports, permissions and simulations using collections. |
| `campaigns/test_security.py` | Tests Excel and output size limits and HTTP caching of results. |
| `campaigns/templates/campaigns/` | HTML templates for the simulation form and results page. |

The main simulation form styles are in `static/css/style_simulation.css`. The user guide is part of the `tutorial` app (Steps 3 and 4).

## 3. Running the module locally

Follow the [installation instructions in the README](../README.md) first. In the activated virtual environment, check that InSillyClo is available:

```bash
insillyclo --help
insillyclo simulate --help
python manage.py runserver
```

With the local server running, open the
[campaign simulation page](http://127.0.0.1:8000/campaigns/).

The project dependencies are in `requirements.txt`. The Campaigns app also uses `openpyxl` to check Excel files. InSillyClo 1.1.0 and openpyxl 3.1.5 are the versions used for the reproducibility tests.

## 4. Simulation inputs

The form needs three main inputs and a default plasmid concentration.

| Input | Description |
|---|---|
| Campaign template (`.xlsx`) | Filled Excel file describing the assembly to simulate. |
| Plasmid source | A ZIP containing `.gb` or `.gbk` files, or a collection already stored in the database. |
| Correspondence table (`.csv`) | Maps plasmid identifiers to the part names used in the template. |
| Default plasmid concentration | Initially set to 200 ng/µL. It must be greater than zero. |

The correspondence file must be a UTF-8 CSV with two or three semicolon-separated columns. For example, the Simple Assembly file starts with the header `pID;Name`.

The user must choose one plasmid source, not both. The selected archive or collection must contain the sequences required by the campaign.

## 5. How a simulation works

```text
Simulation form
       |
       v
Input validation
       |
       v
Uploaded ZIP or collection converted to ZIP
       |
       v
runner.py -> InSillyClo CLI
       |
       v
Output files packaged into a ZIP
       |
       v
Results page and downloads
```

Once the form is valid, `run_campaign()` creates a temporary working directory and saves the input files there. The GenBank files are extracted into a plasmid repository, and InSillyClo is executed using `subprocess.run()`.

The main CLI options used by the runner are:

- `--input-template-filled`
- `--input-parts-file`
- `--plasmid-repository`
- `--default-mass-concentration`
- `--output-dir`

The command starts with `insillyclo --fail-on-error simulate`. Arguments are passed as a list, without using a shell. The runner checks the return code and collects stdout and stderr for error handling.

If the simulation succeeds, the output files are put into a ZIP archive before the temporary directory is deleted. The view then stores the archive in the cache and redirects the user to the results page.

## 6. Advanced settings

I added these settings after the basic Simple and Typed Assembly simulations were working. All of them are optional. If a dilution field is left empty, its argument is not added to the CLI command, so InSillyClo uses its own default.

### Dilution settings

| Parameter | Default shown in the form | InSillyClo argument |
|---|---:|---|
| Output plasmid volume | 10 µL | `--output-plasmid-expected-volume` |
| Enzyme and buffer volume | 2 µL | `--enzyme-and-buffer-volume` |
| Minimum tip volume | 0 µL | `--minimal-tip-volume` |
| Minimum remaining well volume for 10x dilution | 2 µL | `--10x-minimal-remaining-well-volume` |
| Tip volume for 10x dilution | 1 µL | `--10x-tip-volume` |
| Input plasmid concentration in final dilution | 2 fmol/µL | `--concentration-of-input-plasmid-in-output` |

### Individual plasmid concentrations

Not all input plasmids necessarily have the same concentration. The user can upload an additional CSV with the following header:

```text
pID;Mass Concentration
```

The concentrations are given in ng/µL. Non-empty values must be finite and positive. Empty concentration values are accepted, but plasmid IDs cannot be empty or duplicated.

The runner passes this file using `--plasmid-concentration-file`.

### Restriction enzyme and PCR options

The user can enter a restriction enzyme name to request a simulated digestion gel. For PCR, the primer file must use the following CSV header:

```text
primerId;sequence
```

PCR pairs are entered as two comma-separated primer IDs per line. A primer file is required if any pairs are provided.

The corresponding CLI arguments are `--restriction-enzyme-gel`, `--primers-file` and `--primer-pair`.

## 7. Running a simulation from a saved collection

At first, the simulation only worked with an uploaded ZIP. I later added the option to select a collection from the database, so users do not have to download and upload the same plasmids again.

The function `collection_to_zip()` reads the original GenBank text from each plasmid's `genbank` field and creates an archive in memory. This keeps the sequences and annotations instead of rebuilding GenBank files from raw DNA sequences.

Both input methods then use the same runner. There is no separate InSillyClo workflow for saved collections.

Public collections are available to everyone. Private collections are only available to their owners. The permission check is part of the Django form, so manually submitting the ID of another user's private collection is also rejected.

Empty collections and collections with missing GenBank data are rejected before the simulation starts.

## 8. Results and downloads

The results page shows the number of generated plasmids, the total number of output files and the list of downloadable `.gb` files. The user can download one plasmid at a time or the complete ZIP archive.

Depending on the chosen options, the archive can contain GenBank files, CSV dilution tables, JSON data and predicted digestion or PCR gel images. Generated GenBank files can be used as inputs for a later campaign.

Results are stored in the cache with a 15-minute timeout. A randomly generated token saved in the user's session is used to retrieve the archive. There is no permanent campaign history in the current implementation, so users should download their results before they expire or start another simulation.

## 9. Validation, security and error handling

Most input errors are caught before InSillyClo is launched. The form checks extensions, file sizes, readable Excel workbooks, CSV structure and parameter values.

The runner also checks ZIP archives, rejects duplicate GenBank filenames and extracts only GenBank files using their base filenames rather than the paths stored in the archive. The collection export checks plasmid identifiers and rejects duplicate output filenames, including case-only duplicates.

The current limits are:

| Item | Limit |
|---|---:|
| Excel template | 10 MiB |
| Excel archive entries | 2,000 |
| Total uncompressed Excel size | 100 MiB |
| Uploaded or collection-generated ZIP | 50 MiB |
| Correspondence CSV | 5 MiB |
| Individual concentrations CSV | 5 MiB |
| Primer CSV | 5 MiB |
| GenBank files per archive | 2,000 |
| Total uncompressed GenBank size | 100 MiB |
| Total uncompressed simulation output | 100 MiB |
| Result ZIP (checked before reading into memory and again in the view) | 20 MiB |
| InSillyClo subprocess timeout | 180 seconds |

When InSillyClo fails, the runner tries to return a useful message, for example when a required plasmid sequence is missing. Other failures get a more general message, while technical details are kept in the server logs.

During the final review, I added limits on the uncompressed Excel files and on the generated output. I also added `never_cache` to the results page and both download views so that HTTP caches are told not to store the results. The server-side cache still keeps the archive temporarily for downloads.

These checks help with input validation and access control. They are not a complete security audit or a guarantee against every possible resource exhaustion issue.

## 10. Reproducing a simulation

### Simple Assembly: Venus example

The starter files are already available in `data/examples/tutorial/` and can also be downloaded from Step 3 of the website tutorial.

1. Open the simulation page.
2. Upload `Campaign_Venus.xlsx` as the template.
3. Choose the GenBank archive upload option and upload `plamids.zip` (the filename is spelled this way in the repository).
4. Upload `iP_mapping_Simple.csv` as the correspondence table.
5. Keep the default concentration of 200 ng/µL and leave the advanced settings empty.
6. Run the simulation and download the results.

The expected generated plasmids for this example are `pSA001.gb`, `pSA002.gb`, `pSA003.gb` and `pSA004.gb`.

### Testing the collection option

I also ran the Venus example using a collection stored in my local database. The public pYTK collection alone was not enough because it was missing `pMYT039`. For the test, I created a separate collection using the 96 pYTK plasmids and the missing plasmid from the tutorial archive.

All 97 plasmids had GenBank data. The simulation completed successfully and produced four plasmids and 15 output files. This local test collection is not part of the repository, so the supplied ZIP is the easiest way to reproduce the example on a fresh installation.

### Other manual tests

I tested Typed Assembly using the provided `Campaign_display_L1.xlsx` and `iP_mapping_typed.csv` files, as well as simulations with advanced options. The Typed Assembly files came from the original project dataset; they are not part of the three starter files in the website tutorial.

I also checked that changing the output volume affected the dilution results. These manual tests are separate from the automated Django tests.

## 11. Automated tests

To run the Campaigns tests, tutorial tests or the entire Django test suite:

```bash
python manage.py test campaigns -v 1
python manage.py test tutorial -v 1
python manage.py test -v 1
```

Results after the final Campaigns security changes on 4 December 2026:

| Test suite | Passed |
|---|---:|
| Campaign form, runner, errors and views (`campaigns/tests.py`) | 62 |
| Collection exports, permissions and integration (`campaigns/test_collections.py`) | 20 |
| Security checks (`campaigns/test_security.py`) | 5 |
| Campaign tutorial pages (`tutorial/tests.py`) | 7 |
| Total | 94 |

The tests cover valid and invalid inputs, CLI argument construction, simulation failures, timeouts, file downloads, session isolation, collection access permissions and tutorial pages. The five security tests check Excel archive limits, output size limits and the no-store header on result responses.

Some tests mock the InSillyClo subprocess or runner. This makes it possible to test the Django integration without running a real cloning simulation every time. I used real simulations through the website as an additional check.

## 12. Testing in a fresh environment

During development, I was using Django 6.1.3, while
the project's requirements specified Django 5.2.

I wanted to check that someone cloning the repository
could also install and run the project without using
my existing environment.

I created a separate virtual environment and installed
the dependencies from requirements.txt.

| Dependency | Development environment | Fresh environment |
|---|---|---|
| Python | 3.12.3 | 3.12.3 |
| Django | 6.1.3 | 5.2.20 |
| InSillyClo | 1.1.0 | 1.1.0 |
| openpyxl | 3.1.5 | 3.1.5 |
| Biopython | 1.88 | 1.88 |

Before the final security changes, all 89 tests passed in both environments.
No dependency conflicts or missing migrations were detected.

I also ran the Venus example through the website using
the fresh environment, with a default concentration of
200 ng/µL and no advanced parameters.

The simulation generated:

- 4 GenBank files
- 7 CSV files
- 4 JSON files

The downloaded ZIP contained all 15 expected files.
I checked the archive and parsed the four GenBank files
using Biopython.

| Plasmid | Sequence length | Topology |
|---|---:|---|
| pSA001 | 3906 bp | Circular |
| pSA002 | 3926 bp | Circular |
| pSA003 | 3926 bp | Circular |
| pSA004 | 3926 bp | Circular |

This test was useful because some of the automated tests
mock the InSillyClo command. Running an actual simulation
also allowed me to check the CLI integration and the
downloaded results.

The existing local database and system libraries were
reused, so this was a fresh Python environment test,
not a completely fresh machine installation.

I kept the existing Django requirement. InSillyClo and openpyxl were tested with the versions listed above.

## 13. User tutorial

Steps 3 and 4 of the tutorial explain how to configure
a simulation and download or reuse the results.

They include starter files, screenshots of the website,
explanations of the optional settings and troubleshooting tips.

To access the tutorial locally, start the Django server:

```bash
python manage.py runserver
```

Then open:

- [Step 3 - Run your first simulation](http://127.0.0.1:8000/tutorial/step3/)
- [Step 4 - Save and reuse your results](http://127.0.0.1:8000/tutorial/step4/)

These links only work when the Django server is running
locally on port 8000.

## 14. Current limitations

- Simulations run synchronously, so the user has to wait for the request to finish.
- Results are temporary and there is no permanent campaign history.
- A simulation is limited to 180 seconds of InSillyClo execution.
- The automated tests are not a full load test of the simulation service.
- The generated plasmids and gels are predictions and still need experimental validation.
