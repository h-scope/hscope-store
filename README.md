# hscope extension store

This repository is the catalogue behind the **Store** tab in
[hscope](https://github.com/h-scope/hscope). Each extension in the store has a
listing in `extensions/<id>/extension.json`. hscope reads `index.json`, which is
rebuilt automatically from those listings.

The listings only point at code. Each extension's code stays in its author's
own GitHub repository, pinned to one exact commit, and each file is checked by
its SHA-256 hash. hscope installs exactly the code that was reviewed, and
nobody can change it afterwards without a new review.

## Publishing an extension

1. Put your extension in a public GitHub repository. It's a
   [G-Python](https://github.com/sirjonasxx/G-Python) script. See
   [writing extensions](https://github.com/h-scope/hscope/blob/main/extensions/README.md).
2. Push the version you want to publish, and copy the full commit hash.
3. Fork this repository and add `extensions/<id>/extension.json`, using
   [Caesar's listing](extensions/caesar/extension.json) as a template.
4. Run `python tools/store.py check`. It downloads your files, checks the
   hashes and makes sure your Python compiles.
5. Open a pull request. Automatic checks run on it, then a maintainer reviews
   the code before merging.

To publish an update, open a pull request that changes `version`, `commit` and
the file hashes.

### Listing format

| Field | Meaning |
|---|---|
| `id` | Same as the folder name: lowercase letters, digits and `-` |
| `name`, `author`, `description` | Shown in the store. The description can be up to 200 characters. |
| `version` | For example `1.2.0`. hscope offers an update when this changes. |
| `homepage` | Optional link to your repository or page |
| `repo` | `owner/name` of the GitHub repository with the code |
| `commit` | The full 40-character commit hash to install |
| `root` | Optional folder in the repository that holds the extension |
| `files` | Every file to install: `path` in the repository and its `sha256` |
| `entry` | The `.py` file to run, relative to `root` |
| `requirements` | Python packages with versions, for example `g-python==0.1.6`. hscope installs them into the extension's own folder. |

To get a file's hash, run `python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" yourfile.py`.
The file has to match the copy on GitHub exactly, including line endings.

### What gets accepted

- The extension does what its description says and nothing else.
- It doesn't collect passwords, login tickets or personal data. Apart from the
  game connection hscope gives it, it doesn't send anything over the network
  unless its description says so.
- The code is readable. Obfuscated or minified code, and code that downloads
  more code, aren't accepted.

hscope runs extensions without administrator rights, but they still run on
people's computers, so reviews are strict.
