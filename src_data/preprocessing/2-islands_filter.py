import geopandas as gp
import rasterio
import rasterio.mask
from shapely.geometry import mapping
from shapely.ops import transform
from shapely import box
from shapely.geometry import MultiPolygon, Polygon
from collections import OrderedDict
import numpy as np
import os
import logging
from pyproj import CRS, Transformer
import utm
from rtree import index

# Setup
current_folder = os.path.dirname(os.path.abspath(__file__))
project_folder = os.path.join(current_folder, "..", "..")
log_folder = os.path.join(current_folder, 'log')
os.makedirs(log_folder, exist_ok = True)
log_file = os.path.join(log_folder, "islands_filter.log")

logging.basicConfig(
    filename = log_file,
    level = logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="w"
)
logging.getLogger("pyogrio._io").setLevel(logging.WARNING)

import sys
config_path = os.path.join(current_folder, "..", "config.py")
sys.path.append(os.path.dirname(config_path))
import config

file_path = os.path.join(project_folder, "files", "isl_4326.gpkg")
gdf = gp.read_file(file_path)
logging.info(f'Initial islands: {len(gdf)}\n')

# Area filter, drop not relevenat columns
min_surface = config.MIN_AREA
max_surface = config.MAX_AREA
gdf = gdf[['ALL_Uniq', 'Name_USGSO', 'Shape_Leng', 'IslandArea', 'geometry']]
gdf_big_islands = gdf[(gdf['IslandArea'] > max_surface)]
logging.info(f'Big islands excluded: {len(gdf_big_islands)}')
gdf = gdf[(gdf['IslandArea'] >= min_surface) & (gdf['IslandArea'] <= max_surface)]
logging.info(f'Remaining islands after area filter: {len(gdf)}\n')

# Exportation
filtered_folder = os.path.join(project_folder, "islands/filtered_islands")
os.makedirs(filtered_folder, exist_ok = True)
output_path = os.path.join(filtered_folder, "area_filtered_islands.gpkg")
gdf.to_file(output_path, driver = "GPKG")

excluded_folder = os.path.join(project_folder, "islands/excluded_islands")
os.makedirs(excluded_folder, exist_ok = True)
output_path = os.path.join(excluded_folder, "big_islands.gpkg")
gdf_big_islands.to_file(output_path, driver = "GPKG")

# Population file
path_pop = os.path.join(project_folder, "files", "population.tif")
src = rasterio.open(path_pop)

# New columns
gdf['Population'] = 0
gdf['Population_density'] = float(0)

# Iterate for islands
logging.info(f'Iterate islands for population computation.')
for k,(i,isl) in enumerate(gdf.iterrows(), 0):
    if k%1000 == 0 or k == len(gdf)-1:
        logging.info(f'{k} islands made.')
    multi = isl.geometry
    # Valid pixels sum
    out_image, out_transform = rasterio.mask.mask(src, [mapping(multi)], crop = True, all_touched = True)
    no_data_value = src.nodata
    valid_pixels = out_image[out_image != no_data_value]
    island_pop = np.sum(valid_pixels)
    # gdf update
    gdf.loc[i,'Population'] = island_pop
    gdf.loc[i,'Population_density'] = island_pop/gdf.loc[i,'IslandArea']

# Population filter
min_pop = config.MIN_POPULATION
max_pop = config.MAX_POPULATION

gdf_populated = gdf[(gdf['Population'] > max_pop)]
logging.info(f'Islands too populated: {len(gdf_populated)}')
gdf = gdf[(gdf['Population'] >= min_pop) & (gdf['Population'] <= max_pop)]
logging.info(f'Remaining islands after population filter: {len(gdf)}\n')

# Expo
out_path = os.path.join(filtered_folder, "population_filtered_islands.gpkg")
gdf.to_file(out_path, driver = "GPKG")

out_path = os.path.join(excluded_folder, "populated_islands.gpkg")
gdf_populated.to_file(out_path, driver = "GPKG")

# Distance filter, 1km buffer to eliminate islands with ditance from mainland minor to 1km

# Coordinate system
crs_4326 = CRS.from_epsg(4326)

# Buffer generation function
def buffer_isl(multi):
    lon, lat = multi.centroid.x, multi.centroid.y
    # UTM zone identification
    utm_zone = utm.from_latlon(lat, lon)
    utm_crs = 32600 + utm_zone[2]
    crs_m = CRS.from_epsg(utm_crs)
    transformer_dir = Transformer.from_crs(crs_4326, crs_m, always_xy = True)
    transformer_inv = Transformer.from_crs(crs_m, crs_4326, always_xy = True)
    # Coordinate system conversion
    project_to_utm = lambda x, y: transformer_dir.transform(x, y)
    project_to_wgs84 = lambda x, y: transformer_inv.transform(x, y)
    
    # Conversion, buffer, reconversion
    multi_utm = transform(project_to_utm, multi)
    buffer_utm = multi_utm.buffer(1000)
    multi_4326 = transform(project_to_wgs84, buffer_utm)
    return multi_4326

# Islands iteration
logging.info('Iterate islands for buffering.')
gdf['geometry1'] = gdf['geometry'].copy()
for k,(i,isl) in enumerate(gdf.iterrows(), 1):
    if k%500 == 0:
        logging.info(f'{k} islands made.')
    if k == len(gdf):
        logging.info(f'{k} islands made.\n')
    buffer = buffer_isl(gdf.loc[i,'geometry'])
    # Earth limits check
    if buffer.bounds[0]*buffer.bounds[2] > 0:
        gdf.loc[i,'geometry1'] = buffer
    else:
        gdf.loc[i,'geometry1'] = gdf.loc[i,'geometry'].buffer(0.009)

# Object to simplify intersection research
idx = index.Index()
for i, isl in gdf.iterrows():
    idx.insert(i, isl.geometry1.bounds)
# Indexes of elements to drop
to_drop = []

# Big islands previously excluded iteration
logging.info(f'Iterate for {len(gdf_big_islands)} previously excluded big islands intersections.')
for k,(i,isl) in enumerate(gdf_big_islands.iterrows(), 1):
    if k%5 == 0 or k == len(gdf_big_islands):
        logging.info(f'{k} big islands checked')
    candidates = list(idx.intersection(isl.geometry.bounds))
    for cand in candidates:
        geom = gdf.loc[cand].geometry1
        if geom.intersects(isl.geometry):
            to_drop.append(cand)
            
logging.info(f'Too near islands excluded: {len(to_drop)}\n')
del(gdf_big_islands)
to_drop = list(set(to_drop))
# Drop the elements
gdf = gdf.drop(index=to_drop)

# Restart to avoid indexes conflicts
idx = index.Index()
for i, isl in gdf.iterrows():
    idx.insert(i, isl.geometry1.bounds)
to_drop = []

# Populated islands previously excluded iteration
logging.info(f'Iterate for {len(gdf_populated)} previously excluded populated islands intersections.')
for k,(i,isl) in enumerate(gdf_populated.iterrows(), 1):
    if k%5 == 0 or k == len(gdf_populated):
        logging.info(f'{k} populated islands checked')
    candidates = list(idx.intersection(isl.geometry.bounds))
    for cand in candidates:
        geom = gdf.loc[cand].geometry1
        if geom.intersects(isl.geometry):
            to_drop.append(cand)
logging.info(f'Too near islands excluded: {len(to_drop)}\n')
del(gdf_populated)
to_drop = list(set(to_drop))
# Drop the elements
gdf = gdf.drop(index=to_drop)

# Restart to avoid indexes conflicts
idx = index.Index()
for i, isl in gdf.iterrows():
    idx.insert(i, isl.geometry1.bounds)
to_drop = []

# Continents
file_path = os.path.join(project_folder, "files", "continents.gpkg")
gdf1 = gp.read_file(file_path)
# Continents iteration
logging.info(f'Iterate for {len(gdf1)} continents intersections.')
# Excluded islands counter
for k,(i,cont) in enumerate(gdf1.iterrows(),1):
    candidates = list(idx.intersection(cont.geometry.bounds))
    logging.info(f'Continent {k}')
    logging.info(f'Islands to check for intersection: {len(candidates)}')
    for h, cand in enumerate(candidates, 1):
        if h % 100 == 0 or h == (len(candidates)):
            logging.info(f'{h} islands checked')
        geom = gdf.loc[cand].geometry1
        rect = box(geom.bounds[0], geom.bounds[1], geom.bounds[2], geom.bounds[3])
        if rect.intersects(cont.geometry):
            if geom.intersects(cont.geometry):
                to_drop.append(cand)
logging.info(f'Too near islands excluded: {len(to_drop)}\n')
del(gdf1)
to_drop = list(set(to_drop))
# Drop the elements
gdf = gdf.drop(index=to_drop)
# Drop geometry buffer column
gdf = gdf.drop(columns=["geometry1"])
logging.info(f'Remaining islands after all filters: {len(gdf)}\n')

# Expo
out_path = os.path.join(filtered_folder, "final_islands.gpkg")
gdf.to_file(out_path, driver = "GPKG")

# Coordinates rounding

# Functions definition
# Simplify coordinates
def round_coords(polygon, figure):
    rounded_vertexes = [(round(x, figure), round(y, figure)) for x, y in polygon.exterior.coords]
    return(Polygon(rounded_vertexes))
# Delete duplicate points
def remove(polygon):
    no_dup_vert = list(OrderedDict.fromkeys(polygon.exterior.coords))
    if (len(no_dup_vert)>2):
        return Polygon(no_dup_vert)
    else:
        return 0
# Union of previous functions
def simplify(polygon, figure):
    rounded_poly = round_coords(polygon, figure)
    simplified_poly = remove(rounded_poly)
    return simplified_poly

# Islands iteration
logging.info(f'Coordinates 4 rounding')
for k,(i,isl) in enumerate(gdf.iterrows(), 0):
    if k%2000 == 0 or k == len(gdf)-1:
        logging.info(f'{k} islands made')
    original = isl.geometry
    polygons = []
    for h in range(len(original.geoms)):
        poly = simplify(original.geoms[h], 4)
        if poly != 0:
            polygons.append(poly)
    # gdf update
    gdf.loc[i,'geometry'] = MultiPolygon(polygons)
# Expo
out_path = os.path.join(filtered_folder, "final_islands_4.gpkg")
gdf.to_file(out_path, driver = "GPKG")

# Repeat with 2 and 3 figure round
logging.info('Cooridnates 3 rounding')
for k,(i,isl) in enumerate(gdf.iterrows(), 0):
    if k%2000 == 0 or k == len(gdf)-1:
        logging.info(f'{k} islands made')
    original = isl.geometry
    polygons = []
    for h in range(len(original.geoms)):
        polygon = simplify(original.geoms[h], 3)
        if polygon != 0:
            polygons.append(polygon)
    gdf.loc[i,'geometry'] = MultiPolygon(polygons)
out_path = os.path.join(filtered_folder, "final_islands_3.gpkg")
gdf.to_file(out_path, driver = "GPKG")

logging.info('Coordinates 2 rounding')
for k,(i,isl) in enumerate(gdf.iterrows(), 0):
    if k%2000 == 0 or k == len(gdf)-1:
        logging.info(f'{k} islands made')
    original = isl.geometry
    polygons = []
    for h in range(len(original.geoms)):
        polygon = simplify(original.geoms[h], 2)
        if polygon != 0:
            polygons.append(polygon)
    gdf.loc[i,'geometry'] = MultiPolygon(polygons)
out_path = os.path.join(filtered_folder, "final_islands_2.gpkg")
gdf.to_file(out_path, driver = "GPKG")