//! A folder's landing page: the page that says what the folder holds and
//! links down to each part. Two names are read. `Index.md` is the older one.
//! A name that begins `000 ` (`000 Design.md`) is the Ways of Working kit's:
//! the number sorts the page to the top of its folder, and the words after
//! it make the name one a link can use without a path.

use std::fs;
use std::path::Path;

/// Is `name` (a file name, no folders) a landing page's?
pub fn is_landing_name(name: &str) -> bool {
    let lower = name.to_ascii_lowercase();
    let Some(stem) = lower.strip_suffix(".md") else { return false };
    stem == "index" || stem.strip_prefix("000 ").is_some_and(|rest| !rest.trim().is_empty())
}

/// Is the page at `path` a landing page?
pub fn is_landing(path: &str) -> bool {
    is_landing_name(path.rsplit(['/', '\\']).next().unwrap_or(path))
}

/// The landing page of the folder `dir` (forward slashes, from `root`), as a
/// path from `root` in the name it has on disk: its `Index.md` when it has
/// one, else its first `000 ` page by name. None when it has neither.
pub fn of_folder(root: &Path, dir: &str) -> Option<String> {
    let mut names: Vec<String> = fs::read_dir(root.join(dir))
        .ok()?
        .flatten()
        .filter(|e| e.path().is_file())
        .filter_map(|e| e.file_name().to_str().map(str::to_string))
        .filter(|n| is_landing_name(n))
        .collect();
    names.sort_by_key(|n| (!n.eq_ignore_ascii_case("index.md"), n.to_lowercase()));
    names.into_iter().next().map(|n| format!("{dir}/{n}"))
}

/// The landing page of `page`'s section, its top folder (decision 2: one
/// per section). None for a page at the root, a section with no landing
/// page, and the section's landing page itself.
pub fn of_section(root: &Path, page: &str) -> Option<String> {
    let page = page.replace('\\', "/");
    let (section, _) = page.split_once('/')?;
    of_folder(root, section).filter(|found| !found.eq_ignore_ascii_case(&page))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_landing_page_is_named_index_or_begins_with_three_zeros() {
        for name in ["Index.md", "index.md", "INDEX.MD", "000 Design.md", "000 Vanguard Weapons.md"] {
            assert!(is_landing_name(name), "{name}");
        }
        for name in ["Indexing.md", "000.md", "000 .md", "0001 Design.md", "010 Design.md", "000 Design.txt", "000-Design.md", "Index (source).md", "(source) 000 Notes.md"] {
            assert!(!is_landing_name(name), "{name}");
        }
        assert!(is_landing("Design/030 Forms/000 Forms.md") && is_landing("Reference\\Index.md") && is_landing("Index.md"));
        assert!(!is_landing("Design/000 Forms/Web Form.md"), "the folder's name is not the page's");
    }

    #[test]
    fn a_section_has_one_landing_page_under_either_name() {
        let d = tempfile::tempdir().unwrap();
        let root = d.path();
        for dir in ["Design/030 Forms", "Reference/Platform", "Rules", "Current"] {
            fs::create_dir_all(root.join(dir)).unwrap();
        }
        for page in ["Design/000 Design.md", "Design/030 Forms/000 Forms.md", "Reference/Index.md", "Rules/000 Rules.md", "Rules/Index.md", "000 Library.md"] {
            fs::write(root.join(page), "# Page\n").unwrap();
        }
        assert_eq!(of_folder(root, "Design").as_deref(), Some("Design/000 Design.md"));
        assert_eq!(of_folder(root, "Design/030 Forms").as_deref(), Some("Design/030 Forms/000 Forms.md"));
        assert_eq!(of_folder(root, "Rules").as_deref(), Some("Rules/Index.md"), "Index.md first where a folder has both");
        assert_eq!(of_folder(root, "Current"), None);
        assert_eq!(of_folder(root, "Nowhere"), None);

        assert_eq!(of_section(root, "Design/Saves.md").as_deref(), Some("Design/000 Design.md"));
        assert_eq!(of_section(root, "Design\\030 Forms\\020 Web Form.md").as_deref(), Some("Design/000 Design.md"), "the section's, however deep the page");
        assert_eq!(of_section(root, "Design/030 Forms/000 Forms.md").as_deref(), Some("Design/000 Design.md"), "a folder's landing page is a page of its section");
        assert_eq!(of_section(root, "Reference/Platform/Release-dates.md").as_deref(), Some("Reference/Index.md"));
        assert_eq!(of_section(root, "Design/000 Design.md"), None, "never itself");
        assert_eq!(of_section(root, "Current/Roadmap.md"), None, "never the root's");
        assert_eq!(of_section(root, "START-HERE.md"), None);
    }
}
