
### Python application for visualizing Google Takeout photos in a visual timeline view. Indexes the takeout photos to a sqlite db and uses streamlit to visualize the data from a locally run webserver. Uses conda for installing dependencies. Or any other directory structure that contains photos and videos with the specified date and time information in the filenames.

### Create conda environment with required dependencies
conda env create -f environment.yml

### Activate environment
conda activate photo_timeline

### Index data to sqlite
#### NOTE: The indexing uses the filename for storing the datetime information. If the parser cannot store the datetime correctly, the the files will have a constant datetime information. The unparsed files will be exported to "unparsed_files.txt". That information can then be used to add new regex rules, if needed.
python index_photos.py \
    --photos "/path/to/Google Photos" \
    --db photos.db

### Run streamlit server for visualizing the photos
streamlit run photo_timeline_app.py
