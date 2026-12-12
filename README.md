# Gust (Atelier) mesh export and import
A pair of scripts to get the mesh data out of G1M files and back into G1M files.  The output is in .fmt/.ib/.vb/.vgmap files that are compatible with DarkStarSword Blender import plugin for 3DMigoto, and metadata is in JSON format.  Also included is a script to generate a basic glTF model with skeleton that can be used for rigging.

## Tutorials:

Please see the [wiki](https://github.com/eArmada8/gust_stuff/wiki), and the detailed documentation below.

## Credits:
99.9% of my understanding of the G1M format comes from the reverse engineering work of Joschuka (github/Joschuka), and specifically his deprecated fmt_g1m.py plugin for Noesis: https://github.com/Joschuka/fmt_g1m

I also definitely need to thank the Three Houses Research Group (github/three-houses-research-team), and the author of G1M Tools (github/eterniti).  And while I did not use any code from Gust Tools (github/VitaSmith/gust_tools), none of my work would be possible without their amazing work since I would not have access to the G1M files in the first place.

None of this would be possible without the work of DarkStarSword and his amazing 3DMigoto-Blender plugin, of course.

I am very thankful for Joschuka, eterniti, DarkStarSword, the THRG team and VitaSmith for their brilliant work and for sharing that work so freely.

This toolset also utilizes the tstrip module (python file format interface) adapted for [Sega_NN_tools](https://github.com/Argx2121/Sega_NN_tools/) by Argx2121, and I am grateful for its use - it is unmodified and is distributed under its original license.
  
Finally, I want to thank the folks who wrote the glTF specs, tutorial and validator (github/KhronosGroup).

## AI Disclosure

I used AI (Claude, attached to ghidra) as a debugger / decompiler to help me debug persistent errors, and I wrote the code to fix those errors.  Some math functions were written by AI, and some of the NUNO5 subset code as well - all were checked by me.

## Requirements:
1. Python 3.10 and newer is required for use of these scripts.  It is free from the Microsoft Store, for Windows users.  For Linux users, please consult your distro.
2. The numpy and pyquaternion modules for python are needed.  Install by typing "python3 -m pip install pyquaternion" in the command line / shell.  (When installing pyquaternion, numpy will automatically be installed alongside pyquaternion.  The io, re, struct, sys, os, shutil, glob, copy, json, argparse modules are also required, but these are all already included in most basic python installations.)
3. The output can be imported into Blender using DarkStarSword's amazing plugin: https://github.com/DarkStarSword/3d-fixes/blob/master/blender_3dmigoto.py (tested on commit [5fd206c](https://raw.githubusercontent.com/DarkStarSword/3d-fixes/5fd206c52fb8c510727d1d3e4caeb95dac807fb2/blender_3dmigoto.py))
4. g1m_export_meshes.py is dependent on lib_fmtibvb.py, which must be in the same folder.  
g1m_import_meshes.py is dependent on both g1m_export_meshes.py and lib_fmtibvb.py.
5. g1m_import_meshes.py requires the pyffi_tstrip module (the pyffi_tstrip folder and its contents) in the same folder as the script in order to generate triangle strips (used by Atelier Sophie).  If the module is missing, the G1M file will be built with triangle lists instead of triangle strips.

## Usage:
### g1m_export_meshes.py
Double click the python script and it will search the current folder for elixir.json (from Gust Tools) and export the meshes into a folder with the same name as the g1m file; it will assume the first g1m file is the external skeleton.  If it does not find (or cannot read) the elixir.json file, it will look for Atelier-style naming (e.g. PCxxA_MODEL_default.g1m etc) and attempt to process those files by guessing which file is the external skeleton.  Finally, if it cannot find models that way, it will display a list of all g1m files and ask which one you want it to unpack.

Cloth meshes utilizing NUNO1, NUNO3, NUNO5, NUNV1 and NUNS1 will be transformed into regular meshes.  Support for cloth meshes is very preliminary at this time (especially NUNO5), and there is no way to un-transform the transformed meshes at this time for re-import back into the game.

Additionally, it will output a JSON file with metadata from the geometry (G1MG) section, that will be sourced during repacking.

*NOTE:* Newer games (e.g. Atelier Yumia) will save space by having shorter blend weight semantics than blend indices.  The exporter script automatically expands the weights, and the importer script will shrink them again.  When modding, do not use more than the allowed number of weights (taken from the metadata).  For example, if the original mesh used 5 weights per vertex, do not go beyond this limit when modding.  (This may be changeable in the metadata, but I have not experimented with this.)

**Command line arguments:**
`g1m_export_meshes.py [-h] [-o] [-n] [-f] [-s] g1m_filename`

`-h, --help`
Shows help message.

`-o, --overwrite`
Overwrite existing files without prompting.

`-n, --no_buffers`
Using this option will cause the script to write only the metadata JSON, without writing the buffers.

`-f, --full_vertices`
The default behavior of the exporter is to fully separate each submesh from its parent mesh by culling all unused vertices.  Using this option will direct the script to export the entire vertex buffer with each submesh, in a manner identical to G1M tools.

`-s, --skip_transform`
The default behavior of the exporter is to transform cloth meshes (so-called 4D meshes) into 3D space.  Using this command skips transformation.

`-e, --write_empty_buffers`
The default behavior is to skip empty meshes, since those cause Blender imports to fail.  (Fmt and vgmap files are still written.)  These are detected by empty index buffers.  Using this command will cause the scripts to write the buffers, even if they are empty.

**Cloth Mesh Transformation Setting:**
Transforming cloth meshes can be slow.  If you do not have any need for cloth meshes, it would be prudent to disable transformation, either in the command line or (permanently) by editing the python script itself.  There is a line at the top:
`transform_cloth_mesh_default = True`
which you can change to 
`transform_cloth_mesh_default = False`
This will also change the command line argument `-s, --skip_transform` into `-t, --transform` which you would call to enable transforms instead.

### g1m_import_meshes.py
Double click the python script and it will search the current folder for all .g1m files with exported folders, and import the meshes in the folder back into g1mmdl file.  Additionally, it will parse the metadata JSON file (G1MG section) if available and use that information to rebuild the entire geometry (G1MG) section of the G1M file.  This script requires a working g1m file already be present as it does not reconstruct the entire file; only the G1MG section.  The remaining parts of the file are copied unaltered from the intact g1m file.

It will make a backup of the original, then overwrite the original.  It will not overwrite backups; for example if "model.g1m.bak" already exists, then it will write the backup to "model.g1m.bak1", then to "model.g1m.bak2", and so on.

Certain games (e.g. Atelier Sophie) use triangle strips instead of triangle lists.  These strips are converted to lists at the time of export.  If the pyffi_tstrip module (the `pyffi_tstrip` folder and its contents) are present alongside g1m_import_meshes.py, then triangle lists will be converted back into triangle strips at the time of import; otherwise the triangle lists will be used as-is.

*NOTE:* Newer versions of the Blender plugin export .vb0 files instead of .vb files.  Do not attempt to rename .vb0 files to .vb files, just leave them as-is and the scripts will look for the correct file.

*NOTE:* See note above about vertex weight group limits.

**Command line arguments:**
`g1m_import_meshes.py [-h] g1m_filename`

`-h, --help`
Shows help message.

### g1m_expand_vgmap.py
This script alters the bone palette (vgmap) in a g1m by adding other bone palettes to it.  It will first ask you for the submesh you wish to alter (and any other submeshes using the same bone palette will also be altered).  Then it will ask you for a list of other submeshes in the g1m with bone palettes you want to add.  It will then combine them all and replace the original bone palette with the combined palette, then remap all the submeshes using that palette to the new palette.

*NOTE:* Because each submesh in g1m has access to a limited part of the model, this is a way to expand the available geography.  For example, if submesh 0, 1 and 2 cover the torso, pelvis and legs, then expanding submesh 0's palette to that of 0,1,2 will now allow submesh 0 to cover the torso, pelvis and legs.  It alters the palette itself, not the submesh - so if for example submesh 32 also uses the same palette as 0, it will now also have access to the new expanded list of bones.

*NOTE:* This does not work for older games (including Atelier Ryza), because those games have a hard-coded limit of 32 vertex groups per map (or possibly even lower).  This script has been confirmed to work in Atelier Yumia, and will probably work for other new games.

This should be run before exporting a model for modding.  For a workflow, first export and inspect in Blender, and make a plan for expansion.  Then expand the *original unmodded* g1m, then export again, overwriting the export folder.  Re-import everything in Blender, and the new meshes will have the expanded palettes.  If you need more than one palette expanded, run this script more than once.

**Command line arguments:**
`g1m_expand_vgmap.py [-h] g1m_filename`

`-h, --help`
Shows help message.

### g1m_to_basic_gltf.py
Double click the python script to run and it will attempt to convert the G1M model into a basic glTF model, with skeleton (in .glb format).  This tool as written is for obtaining the skeleton for rigging the .fmt/.ib/.vb/.vgmap meshes from the export tool.  *The meshes included in the model are not particularly useful as they cannot be exported back to G1M,* just delete them and import the exported meshes (.fmt/.ib/.vb./vgmap) instead - the tool only includes meshes because Blender refuses to open a glTF file without meshes.  After importing the meshes, Ctrl-click on the armature and parent (Object -> Parent -> Armature Deform {without the extra options}).

It will search the current folder for elixir.json (from Gust Tools) and export the meshes into a folder with the same name as the g1m file; it will assume the first g1m file is the external skeleton.  If it does not find (or cannot read) the elixir.json file, it will look for Atelier-style naming (e.g. PCxxA_MODEL_default.g1m etc) and attempt to process those files by guessing which file is the external skeleton.  Finally, if it cannot find models that way, it will display a list of all g1m files and ask which one you want it to convert.

Cloth meshes are all transformed; there is currently no "skip transformation" option since 4D meshes cannot be incorporated into glTF.

**Command line arguments:**
`g1m_to_basic_gltf.py [-h] [-o] g1m_filename`

`-h, --help`
Shows help message.

`-t, --textformat`
Output .gltf/.bin format instead of .glb format.

`-o, --overwrite`
Overwrite existing files without prompting.

### g1a_export_animation.py
Double click the python script to run and it will attempt to convert a G1A animation into glTF (in .glb format).  The glb files can be directly imported into Blender, but Bone Dir must be set to "Blender (best for re-importing)" upon import or the skeleton will be altered irreversibly, preventing the animation from being linked to a model.  (The model should also use the same Bone Dir setting.)  This tool supports translation, rotation and scale animation channels and dumps any channels that are not on the skeleton.  *You can examine all the data including the unsupported channels in json format using the --dumpanidata command.*

*NOTE:* A compatible skeleton file must be in the folder, either in the form of a dumped skeleton (`skel_data.json`).  Use `g1m_export_meshes.py` on a compatible model to obtain the `skel_data.json` file.  The script will only export animation channels targeted to the skeletal nodes as the NUNO bones do not have a bind pose.  You can still use the --dumpanidata command without a skeleton to obtain all animation data in JSON format.

It will search the current folder for G1A files and convert them all, unless you use command line options.

**Command line arguments:**
`g1a_export_animation.py [-h] [-o] [-t] [-d] g1a_filename`

`-h, --help`
Shows help message.

`-o, --overwrite`
Overwrite existing files without prompting.

`-t, --textformat`
Output .gltf/.bin format instead of .glb format.

`-d, --dumpanidata`
Dump all animation data (including unused channels and unknown channel types) into a .json file.

### yumia_g1m_remove_excess_blendindices.py
Some games, such as Atelier Yumia, have meshes with more BLENDINDICES than BLENDWEIGHT semantics.  Double click the python script and it will search the current folder for all .g1m files with exported folders, and alter all the .fmt files to hide the excess BLENDINDICES semantics from Blender.  When the extra semantics are hidden, the meshes cannot be imported back to G1M - use yumia_g1m_restore_original_fmts.py to restore the original .fmt files.

Note that this script will make a backup of the original fmts, then overwrite the originals.  Do NOT delete the backups, or yumia_g1m_restore_original_fmts.py cannot restore them.

*Note:* This script is no longer needed as of v1.3.20, and is included only for working with older mod folders.

**Command line arguments:**
`yumia_g1m_remove_excess_blendindices.py [-h] mesh_folder`

`-h, --help`
Shows help message.

### yumia_g1m_restore_original_fmts.py
Double click the python script and it will search the current folder for all .g1m files with exported folders, and restore original .fmt files.  This is in complement to yumia_g1m_remove_excess_blendindices.py which hides excess BLENDINDICES semantics from Blender via altering the .fmt files.  As the meshes cannot be imported back to G1M the extra semantics are hidden, restoring the original .fmt files is required for reimport.

If you have delete the backups, yumia_g1m_restore_original_fmts.py cannot restore them.  ***Do not delete the backups!***

**Command line arguments:**
`yumia_g1m_restore_original_fmts.py [-h] mesh_folder`

`-h, --help`
Shows help message.

*Note:* This script is no longer needed as of v1.3.20, and is included only for working with older mod folders.