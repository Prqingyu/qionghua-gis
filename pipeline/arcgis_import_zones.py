# -*- coding: utf-8 -*-
# ArcGIS 10.8 Python 2.7 (32-bit): import zone COLLADA files into a file geodatabase of multipatches.
import arcpy, os, sys, time, glob, json

def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print("usage: arcgis_import_zones.py <out_gdb> <dae_dir> [only_basename]"); return
    gdb = args[0]; dae_dir = args[1]; only = args[2] if len(args) > 2 else None
    parent = os.path.dirname(gdb); name = os.path.basename(gdb)
    if not arcpy.Exists(gdb):
        arcpy.CreateFileGDB_management(parent, name)
    dae_files = sorted(glob.glob(os.path.join(dae_dir, "*.dae")))
    if only:
        dae_files = [f for f in dae_files if os.path.splitext(os.path.basename(f))[0] == only]
    sr = arcpy.SpatialReference(32650)
    for dae in dae_files:
        fc_name = os.path.splitext(os.path.basename(dae))[0]
        fc = os.path.join(gdb, fc_name)
        t0 = time.time()
        if arcpy.Exists(fc):
            if not only:
                sys.stdout.write("SKIP_EXISTING %s\n" % fc_name); sys.stdout.flush(); continue
            arcpy.Delete_management(fc)
        arcpy.Import3DFiles_3d(in_files=dae, out_featureClass=fc, root_per_feature="ONE_FILE_ONE_FEATURE", spatial_reference=sr, y_is_up="Y_IS_UP")
        dt = time.time() - t0
        n = int(arcpy.GetCount_management(fc).getOutput(0))
        sys.stdout.write("IMPORTED %s features=%d sec=%.1f\n" % (fc_name, n, dt)); sys.stdout.flush()

if __name__ == "__main__":
    main()
