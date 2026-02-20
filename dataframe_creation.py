import geopandas as gp
import pickle
import os

project_folder = os.path.dirname(os.path.abspath(__file__))

# Islands dataframe load, geometry column elimination
isl_path = os.path.join(project_folder, "islands", "filtered_islands", "final_islands.gpkg")
gdf = gp.read_file(isl_path)
df = gdf.drop(columns = ['geometry'])
del gdf

# Dictionaries load function
pkl_folder = os.path.join(project_folder, "data")
def data_load(name):
    df[name] = float(0)
    file = name+'.pkl'
    pkl_path = os.path.join(pkl_folder, file)
    with open(pkl_path, 'rb') as file:
        return pickle.load(file)

# Columns names
name_list = ['evi', 'wind_power', 'wind_std', 'offshore_wind', 'gdp_2019', 
            'ec_2019', 'geothermal_potential', 'hydro', 'temp', 
            'prec', 'hdd', 'cdd', 'solar_pow', 'solar_seas_ind', 
            'urban_area', 'urban_area_rel', 'res_area', 'ele_max']
# Data loading
data_dict = {
    name : data_load(name) for name in name_list
}
# Dataframe creation
for i,isl in df.iterrows():
    ID = isl.ALL_Uniq
    for name in name_list:
        df.loc[i, name] = data_dict[name][ID]

# Dataframe with NaN values exportation 
output_path = os.path.join(project_folder, "df_total.csv")
df.to_csv(output_path, index=False, encoding="utf-8")

# Nan elimination
df=df.dropna()
df = df.reset_index(drop=True)

# Fuction to create class labels
def labelling(value, thresholds, labels):
    if value < thresholds[0]:
        return labels[0]
    for i in range(len(thresholds) - 1):
        if thresholds[i] <= value < thresholds[i+1]:
            return labels[i+1]
    if value >= thresholds[-1]:
        return labels[-1]

# Electric consumption label
ec_thresholds =[2, 15, 100]
ec_thresholds = [x * 10**6 for x in ec_thresholds ] # kWh to GWh
ec_labels =['XS','S','M','L']
df['ec_labels'] = df['ec_2019'].apply(labelling, args=(ec_thresholds, ec_labels ))

# Final dataframe exportation
output_path = os.path.join(project_folder, 'df_final.csv')
df.to_csv(output_path, index=False, encoding='utf-8')