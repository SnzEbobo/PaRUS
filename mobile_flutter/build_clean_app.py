import glob, os

# 1. Обновляем file_picker в pubspec.yaml до версии с поддержкой compileSdk 36
pub_path = "pubspec.yaml"
if os.path.exists(pub_path):
    with open(pub_path, "r", encoding="utf-8") as f:
        pub = f.read()
    pub = pub.replace("file_picker: ^8.0.0", "file_picker: ^9.0.0")
    pub = pub.replace("file_picker: ^8.3.7", "file_picker: ^9.0.0")
    with open(pub_path, "w", encoding="utf-8") as f:
        f.write(pub)
    print("PUBSPEC_FILE_PICKER_UPDATED")

# 2. В build.yml ставим gradle.beforeProject для принудительного compileSdk 36 во всех плагинах
old_gradle_line = "printf '\\nsubprojects { afterEvaluate { extensions.findByType(com.android.build.gradle.BaseExtension::class.java)?.compileSdkVersion(36) } }\\n' >> android/build.gradle.kts"
new_gradle_line = "printf '\\ngradle.beforeProject { project.plugins.withId(\"com.android.library\") { project.extensions.configure<com.android.build.gradle.LibraryExtension> { compileSdk = 36 } } }\\n' >> android/build.gradle.kts"

for wf in glob.glob(".github/workflows/*.yml") + glob.glob("../.github/workflows/*.yml"):
    with open(wf, "r", encoding="utf-8") as f:
        txt = f.read()
    if old_gradle_line in txt:
        txt = txt.replace(old_gradle_line, new_gradle_line)
        with open(wf, "w", encoding="utf-8") as f:
            f.write(txt)
        print("WORKFLOW_BEFORE_PROJECT_PATCHED:", wf)