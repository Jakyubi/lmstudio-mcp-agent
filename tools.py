import logging
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class ToolExecutionError(Exception):
    """Exception raised for controlled tool execution errors."""


def get_current_datetime():
    """Returns current date and time"""
    logger.debug("get_current_datetime called")
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_directory(path: str = ".", max_depth: int = 2):
    """Returns directory structure in a readable tree format."""
    root = Path(path).resolve()
    if not root.is_dir():
        raise ToolExecutionError(f"Path '{path}' is not a directory.")

    lines = []
    MAX_FILES_PER_DIR = 20

    def walk(folder: Path, current_depth: int):
        indent = "  " * current_depth
        is_git = " [Git]" if (folder / ".git").is_dir() else ""
        lines.append(f"{indent}[DIR] {folder.name}/{is_git}")

        if current_depth >= max_depth:
            return

        try:
            items = sorted(folder.iterdir(), key=lambda p: p.name.lower())
            files = [item for item in items if not item.is_dir()]
            dirs = [item for item in items if item.is_dir()]

            for d in dirs:
                if d.name.startswith((".", "$", "__")) or d.name == "node_modules":
                    lines.append(f"{indent}  [DIR] {d.name}/ (collapsed folder)")
                else:
                    walk(d, current_depth + 1)

            for f in files[:MAX_FILES_PER_DIR]:
                lines.append(f"{indent}  [FILE] {f.name}")

            hidden_count = len(files) - MAX_FILES_PER_DIR
            if hidden_count > 0:
                lines.append(f"{indent}  ... [and {hidden_count} other files]")

        except PermissionError:
            lines.append(f"{indent}  [LOCK]")

    walk(root, 0)
    return "\n".join(lines)


def read_file(file_path: str):
    """Reads the content of text file (up to 10000 characters)."""
    logger.debug("read_file called")
    if not os.path.exists(file_path):
        raise ToolExecutionError(f"File '{file_path}' doesn't exist.")
    if not os.path.isfile(file_path):
        raise ToolExecutionError(f"Path '{file_path}' is not a file.")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read(10000)
            truncated = ""
            if f.read(1):
                truncated = "\n... [TRUNCATED] File is too long, output truncated."

            if not content.strip():
                return f"File '{file_path}' is empty"
            return f"--- Beginning of file {file_path} ---\n{content}{truncated}\n--- End of file ---"
    except UnicodeDecodeError:
        raise ToolExecutionError(
            f"File '{file_path}' is probably a binary file, not text file."
        )
    except Exception as e:
        raise ToolExecutionError(f"Error reading file: {e}")


def write_file(file_path: str, content: str):
    """Creates a new file or overwrites an existing file with the provided content."""
    logger.debug(f"write_file called for: {file_path}")

    if not file_path or not file_path.strip():
        raise ToolExecutionError("File path cannot be empty.")

    if os.path.isdir(file_path):
        raise ToolExecutionError(
            f"Error: Path '{file_path}' is an existing directory, not a file."
        )

    try:
        # Auto create missing folders
        directory = os.path.dirname(file_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
            logger.info(f"Created missing directory tree: {directory}")

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        file_size = len(content.encode("utf-8"))
        return f"--- File written successfully ---\nPath: {file_path}\nBytes written: {file_size}\n--- End ---"

    except Exception as e:
        logger.exception(f"Error writing to file {file_path}")
        raise ToolExecutionError(f"Error writing file: {e}")


def delete_file(file_path: str):
    """Deletes a specified file."""
    logger.debug(f"delete_file called for: {file_path}")

    if not file_path or not file_path.strip():
        raise ToolExecutionError("File path cannot be empty.")

    if not os.path.exists(file_path):
        raise ToolExecutionError(f"File '{file_path}' does not exist.")

    if os.path.isdir(file_path):
        raise ToolExecutionError(
            f"Error: Path '{file_path}' is a directory, not a file. Use file paths only."
        )

    try:
        os.remove(file_path)
        return f"--- File deleted successfully ---\nPath: {file_path}\n--- End ---"
    except PermissionError:
        raise ToolExecutionError(
            f"Access denied: lack of permissions to delete '{file_path}'."
        )
    except Exception as e:
        logger.exception(f"Error deleting file {file_path}")
        raise ToolExecutionError(f"Error deleting file: {e}")


def rename_file(old_path: str, new_path: str):
    """Renames or moves a file."""
    logger.debug(f"rename_file called: {old_path} -> {new_path}")

    if not os.path.exists(old_path):
        raise ToolExecutionError(f"File '{old_path}' does not exist.")

    if os.path.isdir(new_path):
        new_path = os.path.join(new_path, os.path.basename(old_path))

    if os.path.exists(new_path):
        raise ToolExecutionError(f"Destination '{new_path}' already exists.")

    try:
        dest_dir = os.path.dirname(new_path)
        if dest_dir and not os.path.exists(dest_dir):
            os.makedirs(dest_dir, exist_ok=True)
            logger.info(f"Created missing directory tree: {dest_dir}")

        shutil.move(old_path, new_path)
        return f"File successfully moved/renamed from '{old_path}' to '{new_path}'"
    except Exception as e:
        logger.exception(f"Error moving file from '{old_path}' to '{new_path}'")
        raise ToolExecutionError(f"Error renaming file: {e}")


def git_status(repo_path: str = "."):
    """Returns the current status of the Git repository (short format)"""
    logger.debug("git_status called")
    if not os.path.exists(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' does not exist.")
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        result = subprocess.run(
            ["git", "status", "--short"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        output = result.stdout.strip()
        if not output:
            return f"--- Git status for {repo_path} ---\nWorking tree clean (no changes)\n--- End ---"
        return f"--- Git status for {repo_path} ---\n{output}\n--- End ---"

    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git status exceeded time limit.")
    except subprocess.CalledProcessError as e:
        output = e.stdout.strip() if e.stdout else e.stderr.strip()
        raise ToolExecutionError(f"Git error: {output}")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_diff(repo_path: str = "."):
    """Returns code differences and lists new files."""
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Invalid path: {repo_path}")

    try:
        repo_check = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        if repo_check.returncode != 0:
            raise ToolExecutionError(f"Path '{repo_path}' is not a Git repository.")

        proc_diff = subprocess.run(
            ["git", "diff", "HEAD"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        diff_text = (proc_diff.stdout or "").strip()

        if not diff_text:
            proc_fallback = subprocess.run(
                ["git", "diff"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=False,
                stdin=subprocess.DEVNULL,
                timeout=10,
            )
            diff_text = (proc_fallback.stdout or "").strip()

        proc_new = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        new_files = (proc_new.stdout or "").strip()

        report = ""
        if diff_text:
            report += f"--- MODIFIED FILES ---\n{diff_text}\n\n"
        if new_files:
            report += f"--- NEW UNTRACKED FILES (Use 'read_file' tool to view their content) ---\n{new_files}\n"

        if not report:
            return "No uncommitted changes."

        if len(report) > 8000:
            return report[:8000] + "\n... [TRUNCATED] Diff is too long."

        return report

    except ToolExecutionError:
        raise
    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git diff exceeded time limit.")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(f"Git error: {e}")


def git_commit(repo_path: str, message: str, files_to_add: str = "."):
    """Adds files to the staging area and creates a new commit"""
    logger.debug("git_commit called")
    if not os.path.exists(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' does not exist.")
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        raw_files = files_to_add.strip() if files_to_add else "."
        targets = ["."] if raw_files == "." else raw_files.split()

        for t in targets:
            if t.startswith("-"):
                return f"Error: Flag '{t}' is not allowed in file targets."

        # Phase 1: git add
        subprocess.run(
            ["git", "add", "--"] + targets,
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )

        # Phase 2: git commit
        commit_result = subprocess.run(
            ["git", "commit", "-m", message],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )

        return f"--- Commit successful ---\n{commit_result.stdout.strip()}\n--- End ---"

    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git operations exceeded time limit.")
    except subprocess.CalledProcessError as e:
        output = e.stdout.strip() if e.stdout else e.stderr.strip()
        raise ToolExecutionError(f"Git error: {output}")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_push(repo_path: str):
    """Pushes committed changes to the remote repository"""
    logger.debug("git_push called")
    if not os.path.exists(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' does not exist.")
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        push_result = subprocess.run(
            ["git", "push"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=20,
        )
        output = (
            push_result.stderr.strip()
            if push_result.stderr
            else push_result.stdout.strip()
        )
        return f"--- Push successful ---\n{output}\n--- End ---"

    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git push exceeded time limit.")
    except subprocess.CalledProcessError as e:
        output = e.stdout.strip() if e.stdout else e.stderr.strip()
        raise ToolExecutionError(f"Git error: {output}")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_pull(repo_path: str = "."):
    """Pulls changes from the remote repository safely"""
    logger.debug("git_pull called")
    if not os.path.exists(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' does not exist.")
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        result = subprocess.run(
            ["git", "pull", "--no-rebase"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=20,
        )
        output = result.stdout.strip() or result.stderr.strip()
        return f"--- Pull successful ---\n{output}\n--- End ---"

    except subprocess.CalledProcessError as e:
        error_output = (e.stdout + "\n" + e.stderr).strip()

        merge_head = subprocess.run(
            ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"],
            cwd=repo_path,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        if merge_head.returncode == 0:
            subprocess.run(
                ["git", "merge", "--abort"],
                cwd=repo_path,
                capture_output=True,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            raise ToolExecutionError(
                f"Conflict detected during git pull! Merge was automatically aborted to preserve repository state. "
                f"Conflicting files need to be resolved manually by the developer.\nDetails:\n{error_output}"
            )

        raise ToolExecutionError(f"Git error: {error_output}")
    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git pull exceeded time limit.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_init(repo_path: str = "."):
    """Initializes an empty Git repository with 'main' as the default branch."""
    logger.debug(f"git_init called for {repo_path}")
    if not os.path.exists(repo_path):
        os.makedirs(repo_path, exist_ok=True)
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        result = subprocess.run(
            ["git", "init", "-b", "main"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        return f"--- Git init successful ---\n{result.stdout.strip()}\n--- End ---"
    except subprocess.CalledProcessError as e:
        raise ToolExecutionError(f"Git error: {e.stderr.strip() or e.stdout.strip()}")
    except Exception as e:
        raise ToolExecutionError(str(e))


def github_repo_create(name: str, is_private: bool = False, repo_path: str = "."):
    """Creates a new repository on the GitHub account and links it to the local directory"""
    logger.debug(f"github_repo_create called for {name} in {repo_path}")

    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a valid directory.")

    visibility = "--private" if is_private else "--public"

    try:
        result = subprocess.run(
            [
                "gh",
                "repo",
                "create",
                name,
                visibility,
                "--source=.",
                "--remote=origin",
                "--push",
            ],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=20,
        )

        output = result.stderr.strip() if result.stderr else result.stdout.strip()
        return (
            f"--- GitHub Repo Creation Successful ---\n"
            f"Name: {name} (Private: {is_private})\n"
            f"Details: {output}\n"
            f"Remote 'origin' has been added to the local repository.\n"
            f"--- End ---"
        )

    except subprocess.CalledProcessError as e:
        err_msg = e.stderr.strip() if e.stderr else e.stdout.strip()
        raise ToolExecutionError(f"GitHub CLI error: {err_msg}")
    except FileNotFoundError:
        raise ToolExecutionError(
            "'gh' command not found. Please install GitHub CLI and run 'gh auth login' on your system."
        )
    except subprocess.TimeoutExpired:
        raise ToolExecutionError("GitHub API request exceeded time limit.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_clone(url: str, target_path: str = "."):
    """Clones a repository into the specified directory."""
    logger.debug(f"git_clone called for {url} into {target_path}")

    url = (url or "").strip()

    if not url.startswith(("https://", "git@")):
        raise ToolExecutionError(
            "Only remote repository URLs starting with 'https://' or 'git@' are allowed."
        )

    if os.path.isdir(target_path) and os.listdir(target_path):
        raise ToolExecutionError(
            f"Target directory '{target_path}' already exists and is not empty."
        )

    os.makedirs(target_path, exist_ok=True)

    try:
        result = subprocess.run(
            ["git", "clone", url, "."],
            cwd=target_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=60,
        )
        output = result.stderr.strip() if result.stderr else result.stdout.strip()
        return f"--- Clone successful ---\n{output}\nRepo cloned to: {target_path}\n--- End ---"
    except subprocess.CalledProcessError as e:
        raise ToolExecutionError(f"Git error: {e.stderr.strip() or e.stdout.strip()}")
    except Exception as e:
        raise ToolExecutionError(str(e))


def git_undo_last_commit(repo_path: str = "."):
    """Undoes the last local commit while preserving all changes in the working directory (git reset HEAD~1)"""
    logger.debug("git_undo_last_commit called")
    if not os.path.exists(repo_path) or not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a valid directory.")

    try:
        result = subprocess.run(
            ["git", "reset", "HEAD~1"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        output = result.stdout.strip() or result.stderr.strip()
        return f"--- Successfully undone last commit ---\n{output}\nAll file changes were kept as uncommitted."
    except subprocess.CalledProcessError as e:
        raise ToolExecutionError(f"Git error: {e.stderr.strip() or e.stdout.strip()}")
    except Exception as e:
        raise ToolExecutionError(str(e))


def search_code(query: str, path: str = ".", max_results: int = 50):
    """Searches for a text pattern in files using git grep."""
    logger.debug(f"search_code called for: '{query}' in '{path}'")

    if not os.path.exists(path):
        raise ToolExecutionError(f"Path '{path}' does not exist.")
    if not query or not query.strip():
        raise ToolExecutionError("Search query cannot be empty.")

    try:
        result = subprocess.run(
            ["git", "grep", "-n", "-i", "-I", "-e", query.strip(), "--", "."],
            cwd=path,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )

        if result.returncode == 1:
            return f"No matches found for '{query}' in {path}."
        if result.returncode != 0:
            err = result.stderr.strip() or result.stdout.strip()
            raise ToolExecutionError(f"Git grep error: {err}")

        lines = [line for line in result.stdout.splitlines() if line.strip()]
        if not lines:
            return f"No matches found for '{query}' in {path}."

        truncated = len(lines) > max_results
        displayed_lines = lines[:max_results]

        output = "\n".join(displayed_lines)
        footer = (
            f"\n... [TRUNCATED: Showing first {max_results} matches]"
            if truncated
            else "\n--- End ---"
        )
        return f"--- Search results for '{query}' ---\n{output}{footer}"

    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Search operation timed out.")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(str(e))


def get_recent_commits(repo_path: str = ".", count: int = 5):
    """Returns a concise list of recent git commits."""
    logger.debug(f"get_recent_commits called for {repo_path}, count={count}")
    if not os.path.exists(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' does not exist.")
    if not os.path.isdir(repo_path):
        raise ToolExecutionError(f"Path '{repo_path}' is not a folder.")

    try:
        safe_count = max(1, min(count, 20))
        result = subprocess.run(
            [
                "git",
                "log",
                f"-n{safe_count}",
                "--pretty=format:%h | %ad | %s",
                "--date=short",
            ],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )
        output = result.stdout.strip()
        if not output:
            return f"--- Recent commits for {repo_path} ---\nNo commits found.\n--- End ---"
        return f"--- Recent commits (last {safe_count}) for {repo_path} ---\n{output}\n--- End ---"

    except subprocess.TimeoutExpired:
        raise ToolExecutionError("Git log exceeded time limit.")
    except subprocess.CalledProcessError as e:
        output = e.stdout.strip() if e.stdout else e.stderr.strip()
        raise ToolExecutionError(f"Git error: {output}")
    except FileNotFoundError:
        raise ToolExecutionError("'git' command not found. Check git installation.")
    except Exception as e:
        raise ToolExecutionError(str(e))
