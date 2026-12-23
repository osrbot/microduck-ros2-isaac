# Licensing

Original code and upstream model meshes use different licenses. Check the
terms for each before using or redistributing them.

## Original project code

Scripts, ROS packaging, launch files, validators, and documentation written for
this project are licensed under Apache-2.0. The root `LICENSE` applies to those
original contributions.

## Upstream-derived robot assets

The December 2026 pinned upstream [LICENSE-MODELS.md](https://github.com/pollen-robotics/microduck_rl/blob/5cb94acc14fdaeca0e0e2b20e076b18761db0aaf/LICENSE-MODELS.md)
explicitly separates STL meshes (**CC BY-NC-SA 4.0**) from MJCF XML, export
configuration and `.part` metadata (**Apache-2.0**).

The generated Xacro description is Apache-2.0, but its referenced STL meshes
remain CC BY-NC-SA 4.0. USD contains converted mesh geometry and must retain
those mesh terms. See [model and source versions](../reference/upstream-alignment)
for the source of the bundled USD.

For publication:

- preserve Pollen Robotics attribution and `NOTICE-MICRODUCK.md`;
- retain [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)
  notices and identify changes to mesh adaptations;
- do not claim that every file is OSI-approved open-source;
- request written clarification before commercial, sponsored, or monetized use
  where the non-commercial restriction may matter.

Released ONNX policies are fetched to ignored `reference/policies/` and are
not bundled. The walking and playground model cards specify Apache-2.0.
The [grasp model card](https://huggingface.co/pollen-robotics/microduck-object-grasp-v2/blob/2e8fe185656ea5f8a30472f8f9ccceaa47952194/README.md)
does not list a license. The downloader checks the SHA-256 of each card and its weights.

The separately retained historical sit/stand weight comes from the Apache-2.0
[runtime revision](https://github.com/pollen-robotics/microduck/blob/590b986bd8c0d50ae02cb3ea2f59c463b6828168/LICENSE)
recorded in `upstream.lock`; it is also downloaded to ignored `reference/`, not bundled.

The license attached to each file defines the applicable terms.
