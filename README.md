
### Python application for visualizing Google Takeout photos in a visual timeline view. Indexes the takeout photos to a sqlite db and uses streamlit to visualize the data from a locally run webserver. Uses conda for installing dependencies. Or any other directory structure that contains photos and videos with the specified date and time information in the filenames.

### Create conda environment with required dependencies
conda env create -f environment.yml

### Activate environment
conda activate photo_timeline

### Index data to sqlite
python index_photos.py \
    --photos "/path/to/Google Photos" \
    --db photos.db

### Run streamlit server for visualizing the photos
streamlit run photo_timeline_app.py
