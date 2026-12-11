import glob

gradle_line = "printf '\\nsubprojects { afterEvaluate { extensions.findByType(com.android.build.gradle.BaseExtension::class.java)?.compileSdkVersion(36) } }\\n' >> android/build.gradle.kts\n          flutter build apk"

found = False
for wf in glob.glob(".github/workflows/*.yml") + glob.glob("../.github/workflows/*.yml"):
    with open(wf, "r", encoding="utf-8") as f:
        txt = f.read()
    if "flutter build apk" in txt and "compileSdkVersion(36)" not in txt:
        txt = txt.replace("flutter build apk", gradle_line)
        with open(wf, "w", encoding="utf-8") as f:
            f.write(txt)
        print("SUCCESS_PATCHED:", wf)
        found = True

if not found:
    print("WORKFLOW_ALREADY_PATCHED_OR_NOT_FOUND")