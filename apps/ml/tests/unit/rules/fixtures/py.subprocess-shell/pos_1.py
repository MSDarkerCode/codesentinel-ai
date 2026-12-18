import subprocess


def archive(folder):
    subprocess.run("tar czf out.tgz " + folder, shell=True, check=True)
