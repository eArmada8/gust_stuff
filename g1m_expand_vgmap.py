# Script to expand joint palettes (vgmaps) in G1M files.
#
# Based primarily off the work of GitHub/Joschuka, GitHub/three-houses-research-team,
# and GitHub/eterniti (G1M Tools), huge thank you!
#
# This code depends on g1m_export_meshes.py, g1m_export_meshes.py, and lib_fmtibvb.py
# being in the same folder.
#
# Steps:
# 1. Run this script (in the folder with the g1m file).
# 2. When asked, tell the script which submesh you want expanded.
# 3. When asked, tell the script all the submeshes with vgmaps you want to add
#
# For command line options:
# /path/to/python3 g1m_expand_vgmap.py --help
#
# GitHub eArmada8/gust_stuff

try:
    import glob, os, io, sys, re, copy, struct, shutil, json
    from lib_fmtibvb import *
    from g1m_export_meshes import *
    from g1m_import_meshes import *
except ModuleNotFoundError as e:
    print("Python module missing! {}".format(e.msg))
    input("Press Enter to abort.")
    raise

def merge_palettes (model_mesh_metadata, to_replace, to_join):
    i = [i for i in range(len(model_mesh_metadata['sections'])) if model_mesh_metadata['sections'][i]['type'] == "JOINT_PALETTES"][0]
    old_palette_order = [x['jointIndex'] for x in model_mesh_metadata['sections'][i]['data'][to_replace]['joints']]
    new_palette_dict = {}
    for j in to_join:
        new_palette_dict.update({x['jointIndex']:x for x in model_mesh_metadata['sections'][i]['data'][j]['joints']})
    new_palette_order = sorted(list(set(new_palette_dict.keys())))
    new_palette = [new_palette_dict[x] for x in new_palette_order]
    model_mesh_metadata['sections'][i]['data'][to_replace]['joints'] = new_palette
    old_to_new_map = [new_palette_order.index(x) * 3 for x in old_palette_order]
    return (model_mesh_metadata, old_to_new_map, len(new_palette_order))

def remap_vgmaps_for_merged_palettes (composite_vb, offset, run_len, old_to_new_map):
    blend_indices = [i for i in range(len(composite_vb['fmt']['elements']))
        if composite_vb['fmt']['elements'][i]['SemanticName'] == 'BLENDINDICES']
    blend_weights = [i for i in range(len(composite_vb['fmt']['elements']))
        if composite_vb['fmt']['elements'][i]['SemanticName'] == 'BLENDWEIGHT']
    bl_idx_len = sum([len(composite_vb['vb'][x]['Buffer'][0]) for x in blend_indices])
    weight_buffer = []
    for i in range(offset, offset + run_len):
        weights = [x for y in [composite_vb['vb'][z]['Buffer'][i] for z in blend_weights] for x in y]
        if (1.0 - sum(weights)) > 1e-5:
            weights.append(1.0 - sum(weights)) # This may make weights longer than indices, that's ok
        while len(weights) < bl_idx_len:
            weights.append(0.0)
        weight_buffer.append(weights)
    for i in range(offset, offset + run_len):
        for j in range(len(blend_indices)):
            for k in range(len(composite_vb['vb'][blend_indices[j]]['Buffer'][i])):
                if ((composite_vb['vb'][blend_indices[j]]['Buffer'][i][k] != 0)
                        or (weight_buffer[i - offset][j*4+k] > 0.0)): # True Weight
                    composite_vb['vb'][blend_indices[j]]['Buffer'][i][k] = old_to_new_map[
                        composite_vb['vb'][blend_indices[j]]['Buffer'][i][k] // 3]
    return (composite_vb)

def expand_blend_indices_in_fmt (fmt):
    blend_indices = [i for i in range(len(fmt['elements']))
        if fmt['elements'][i]['SemanticName'] == 'BLENDINDICES']
    for i in blend_indices:
        fmt['elements'][i]['Format'] = 'R16G16B16A16_UINT'
    stride = 0
    for i in range(len(fmt['elements'])):
        fmt['elements'][i]['AlignedByteOffset'] = str(stride)
        stride += get_stride_from_dxgi_format(fmt['elements'][i]['Format'])
    fmt['stride'] = str(stride)
    return(fmt)

# This will query the user, using submesh numbers (more intuitive than joint palette indices)
def query_replace_and_join (model_mesh_metadata):
    i = [i for i in range(len(model_mesh_metadata['sections'])) if model_mesh_metadata['sections'][i]['type'] == "JOINT_PALETTES"][0]
    subvbs = [x for x in model_mesh_metadata['sections'] if x['type'] == "SUBMESH"][0]
    lod_data = [x for x in model_mesh_metadata["sections"] if x['type'] == 'MESH_LOD'][0]
    cloth_id_dict = {} # Only joint palettes from non-cloth meshes can be manipulated
    for entry in lod_data['data'][0]['lod']:
        cloth_id = entry['clothID']
        for i in entry['indices']:
            cloth_id_dict[i] = cloth_id
    safe_subvbs = [i for i in range(len(subvbs['data'])) if i in cloth_id_dict and cloth_id_dict[i] == 0]
    print("The following submeshes have palettes that can be expanded:")
    print("{}".format(safe_subvbs))
    to_replace = -1
    while to_replace == -1:
        raw_input = input("Please choose a submesh to expand: ")
        if raw_input.isdigit() and int(raw_input) in safe_subvbs:
            to_replace = subvbs['data'][int(raw_input)]['bonePaletteIndex']
        else:
            print("Invalid entry!")
    all_subvb_matches = [i for i in range(len(subvbs['data'])) if subvbs['data'][i]['bonePaletteIndex'] == to_replace]
    if len(all_subvb_matches) > 1:
        print("Submeshes {} share the same palette, they all will be expanded.".format(all_subvb_matches))
    to_join = []
    while len(to_join) < 1:
        print("Please choose submeshes with joint palettes you want to add.")
        raw_input = input("Input list separated by comma (e.g. 1,2,3): ")
        raw_arr = [x.strip() for x in raw_input.split(',')]
        if all([x.isdigit() and int(x) in safe_subvbs for x in raw_arr]):
            to_join = [subvbs['data'][int(x)]['bonePaletteIndex'] for x in raw_arr]
        else:
            print("Invalid entry!")
    to_join = sorted(list(set(to_join + [to_replace])))
    return(to_replace, to_join)

def build_g1mg_expand(g1m_name, e = '<'):
    # Retrieve G1MG section from the current G1M file, as there will be sections we do not rebuild
    g1mg_stream = parseG1MforG1MG(g1m_name)
    model_mesh_metadata = parseG1MG(g1mg_stream, e)
    subvbs = [x for x in model_mesh_metadata['sections'] if x['type'] == "SUBMESH"][0]
    if len(subvbs['data']) == 0:
        print("{} has no meshes, skipping.".format(g1m_name))
        return False
    to_replace, to_join = query_replace_and_join (model_mesh_metadata)
    # Load all the buffers from the g1m - needed for rebuilding (and blend index expansion)
    fmts = generate_fmts(model_mesh_metadata)
    ibs = [x for x in model_mesh_metadata['sections'] if x['type'] == "INDEX_BUFFER"][0]
    subvbs = [x for x in model_mesh_metadata['sections'] if x['type'] == "SUBMESH"][0]
    composite_vbs = []
    submesh_info_keys = ["submeshFlags", "vertexBufferIndex", "bonePaletteIndex", "boneIndex", "unknown",
        "shaderParamIndex", "materialIndex", "indexBufferIndex", "primitive_count", "indexBufferPrimType",
        "vertexBufferOffset", "vertexCount", "indexBufferOffset", "indexCount"]
    mesh_with_subs = find_submeshes(model_mesh_metadata)
    for i in mesh_with_subs:
        mesh_fmt = fmts[i]
        ib_i = subvbs['data'][mesh_with_subs[i][0]]['indexBufferIndex']
        composite_ib = numpy.frombuffer(g1mg_stream, dtype = e+'u'+str(ibs['data'][ib_i]['stride']),
            count = ibs['data'][ib_i]['count'], offset = ibs['data'][ib_i]['offset']).tolist()
        composite_vb = generate_vb(i, g1mg_stream, model_mesh_metadata, fmts, e)
        vbsub_info = {}
        for j in range(len(mesh_with_subs[i])):
            vbsub_info[mesh_with_subs[i][j]] = {x:subvbs['data'][mesh_with_subs[i][j]][x] for x in submesh_info_keys}
        composite_vbs.append({'original_vb_num': i, 'fmt': mesh_fmt, 'vb': composite_vb, 'ib': composite_ib,
            'vbsub_info': vbsub_info})
    bounding_box = model_mesh_metadata['bounding_box']
    # Expand the palette of `to_replace` to include all the joints in the `to_join` palettes
    model_mesh_metadata, old_to_new_map, new_palette_len = merge_palettes (model_mesh_metadata, to_replace, to_join)
    # Remap vertex groups in all submeshes using `to_replace` palette to use the merged palette
    to_remap = [i for i in range(len(subvbs['data'])) if subvbs['data'][i]['bonePaletteIndex'] == to_replace]
    to_expand = [] # No need to check if R8 or R16, will expand R8 to R16 if needed, keep R16 as-is
    for i in mesh_with_subs:
        if any([x in mesh_with_subs[i] for x in to_remap]):
            to_expand.append(i)
            subs_to_remap = [j for j in range(len(mesh_with_subs[i])) if mesh_with_subs[i][j] in to_remap]
            for j in subs_to_remap:
                offset = subvbs['data'][mesh_with_subs[i][j]]['vertexBufferOffset']
                run_len = subvbs['data'][mesh_with_subs[i][j]]['vertexCount']
                composite_vbs[i] = remap_vgmaps_for_merged_palettes(composite_vbs[i], offset, run_len, old_to_new_map)
    # Expand blend indices from R8 to R16 if there are more than 86 vertex groups
    if new_palette_len > 86:
        print("Warning: The expanded palette is large and requires 16-bit indices.  This may not be compatible some games.")
        for i in to_expand:
            composite_vbs[i]['fmt'] = expand_blend_indices_in_fmt(composite_vbs[i]['fmt'])
    # Return the final rebuilt stream
    return(rebuild_g1mg_stream(g1mg_stream, model_mesh_metadata, composite_vbs, bounding_box, e))

def build_g1m_with_palette_merge (g1m_name):
    if os.path.exists(g1m_name + '.g1m'):
        with open(g1m_name + '.g1m', "rb") as f:
            print("Processing {0}...".format(g1m_name))
            file = {}
            file["file_magic"], = struct.unpack(">I", f.read(4))
            if file["file_magic"] == 0x5F4D3147:
                e = '<' # Little Endian
            elif file["file_magic"] == 0x47314D5F:
                e = '>' # Big Endian
            else:
                print("not G1M!") # Figure this out later
                sys.exit()
            # Pack G1MG and G1MF here, to insert into G1M. (Endianness is needed)
            file["file_version"] = f.read(4).hex()
            file["file_size"], = struct.unpack(e+"I", f.read(4))
            chunks = {}
            chunks["starting_offset"], chunks["reserved"], chunks["count"] = struct.unpack(e+"III", f.read(12))
            new_g1mg_data = build_g1mg_expand(g1m_name, e)
            if new_g1mg_data is False:
                return(False)
            new_g1mf_data = build_g1mf(new_g1mg_data, g1m_name, e)
            # Move back to beginning to start rebuild
            f.seek(chunks["starting_offset"])
            new_g1m_data = bytes()
            for i in range(chunks["count"]):
                chunk = {}
                chunk["start_offset"] = f.tell()
                chunk["magic"] = f.read(4).decode("utf-8")
                chunk["version"] = f.read(4).hex()
                chunk["size"], = struct.unpack(e+"I", f.read(4))
                if chunk["magic"] in ['G1MF', 'FM1G']:
                    new_g1m_data += new_g1mf_data # Replace section
                    f.seek(chunk["start_offset"]+chunk["size"],0)
                elif chunk["magic"] in ['G1MG', 'GM1G']:
                    new_g1m_data += new_g1mg_data # Replace section
                    f.seek(chunk["start_offset"]+chunk["size"],0)
                else:
                    f.seek(chunk["start_offset"],0) # Move to beginning
                    new_g1m_data += f.read(chunk["size"]) # Read section
            f.seek(0)
            new_g1m_header = f.read(8)
            new_g1m_header += struct.pack(e+"I", len(new_g1m_data) + 24)
            f.seek(4,1)
            new_g1m_header += f.read(12)
        return(new_g1m_header + new_g1m_data)
    else:
        return(False)

def process_g1m_for_palette_merge (g1m_name):
    new_g1m_data = build_g1m_with_palette_merge(g1m_name)
    if not new_g1m_data == False:
        # Instead of overwriting backups, it will just tag a number onto the end
        backup_suffix = ''
        if os.path.exists(g1m_name + '.g1m.bak' + backup_suffix):
            backup_suffix = '1'
            if os.path.exists(g1m_name + '.g1m.bak' + backup_suffix):
                while os.path.exists(g1m_name + '.g1m.bak' + backup_suffix):
                    backup_suffix = str(int(backup_suffix) + 1)
            shutil.copy2(g1m_name + '.g1m', g1m_name + '.g1m.bak' + backup_suffix)
        else:
            shutil.copy2(g1m_name + '.g1m', g1m_name + '.g1m.bak')
        with open(g1m_name + '.g1m','wb') as f:
            f.write(new_g1m_data)

if __name__ == "__main__":
    # Set current directory
    if getattr(sys, 'frozen', False):
        os.chdir(os.path.dirname(sys.executable))
    else:
        os.chdir(os.path.abspath(os.path.dirname(__file__)))

    # If argument given, attempt to process file in argument
    if len(sys.argv) > 1:
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument('g1m_filename', help="Name of g1m file to process (required).")
        args = parser.parse_args()
        if os.path.exists(args.g1m_filename) and args.g1m_filename[-4:].lower() == '.g1m':
            process_g1m_for_palette_merge(args.g1m_filename[:-4])
    else:
        g1m_files = glob.glob('*.g1m')
        for i in range(len(g1m_files)):
            process_g1m_for_palette_merge(g1m_files[i][:-4])
