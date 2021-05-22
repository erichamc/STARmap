#!/usr/bin/env python
#
# If https is not working, check logs in traefik container of autohttps pod.
# If the ACME challenge is not working, delete the autohttps pod and wait for
# to restart.

import argparse
import subprocess


def main(tag, update, diff, helm_args):
    if update:
        print("Updating helm subcharts")
        subprocess.run(["helm", "dependency", "update", "starchart"], check=True)

    if diff:
        print("Diffing helm chart against deployment")
        cmd = ["helm", "diff", "upgrade"]
    else:
        print("Installing/updating helm chart")
        cmd = ["helm", "upgrade", "--wait", "--install"]

    cmd.extend(
        [
            "starchart",
            "starchart",
            "--namespace",
            "starmap",
            "--values",
            "starchart/values.yaml",
            "--values",
            "starchart_prod.yaml",
            "--values",
            "secrets.yaml",
        ]
    )

    image_tags = [
        "daskhub.jupyterhub.singleuser.image.tag",
        "daskhub.dask-gateway.gateway.backend.image.tag",
        "frontend.image.tag",
        "runner.image.tag",
        "dask_manager.image.tag",
        "viewer.image.tag",
    ]
    for image_tag in image_tags:
        cmd.extend(["--set", f"{image_tag}={tag}"])

    cmd.extend(helm_args)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-t", "--tag", type=str, required=True, help="Starmap package tag"
    )
    parser.add_argument("-u", "--update", action="store_true", help="Update subcharts")
    parser.add_argument(
        "-d", "--diff", action="store_true", help="Diff against deployed charts"
    )
    args, helm_args = parser.parse_known_args()
    main(args.tag, args.update, args.diff, helm_args)
