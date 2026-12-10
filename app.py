"""Flask API for storing JSON documents in MongoDB."""

import os
from datetime import datetime, timezone

from bson import ObjectId
from dotenv import load_dotenv
from flask import Flask, current_app, jsonify, request
from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import RequestEntityTooLarge


DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
MAX_REQUEST_BYTES = 1_000_000

load_dotenv()


def create_app(mongo_client=None):
    """Create the API and its MongoDB connection."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES

    if mongo_client is None:
        mongo_client = MongoClient(
            os.environ.get("MONGODB_URI", "mongodb://localhost:27017/"),
            serverSelectionTimeoutMS=3000,
            connectTimeoutMS=3000,
        )

    database = mongo_client[os.environ.get("MONGO_DATABASE", "flask_db")]
    documents = database.data

    def database_error():
        current_app.logger.exception("MongoDB request failed")
        return jsonify({"error": "The database is temporarily unavailable."}), 503

    def serialize_document(document):
        document["id"] = str(document.pop("_id"))
        return document

    @app.errorhandler(RequestEntityTooLarge)
    def request_too_large(_error):
        return jsonify({"error": "JSON request must be 1 MB or smaller."}), 413

    @app.get("/")
    def index():
        now = datetime.now(timezone.utc).isoformat()
        return f"Welcome to the Flask app! Current UTC time: {now}"

    @app.get("/health/live")
    def liveness():
        return jsonify({"status": "alive"}), 200

    @app.get("/health/ready")
    def readiness():
        try:
            database.command("ping")
        except PyMongoError:
            return jsonify({"status": "not ready", "dependency": "mongodb"}), 503
        return jsonify({"status": "ready"}), 200

    @app.route("/data", methods=["GET", "POST"])
    def data_collection():
        if request.method == "POST":
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json."}), 415

            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return jsonify({"error": "Request body must be a JSON object."}), 400

            try:
                result = documents.insert_one(payload)
            except PyMongoError:
                return database_error()

            return jsonify({"status": "Data inserted", "id": str(result.inserted_id)}), 201

        try:
            page_size = int(request.args.get("limit", DEFAULT_PAGE_SIZE))
            offset = int(request.args.get("offset", 0))
        except ValueError:
            return jsonify({"error": "limit and offset must be integers."}), 400

        if not 1 <= page_size <= MAX_PAGE_SIZE or offset < 0:
            return jsonify({"error": "limit must be 1-100 and offset must be 0 or greater."}), 400

        try:
            page = list(
                documents.find().sort("_id", ASCENDING).skip(offset).limit(page_size)
            )
            total = documents.count_documents({})
        except PyMongoError:
            return database_error()

        return jsonify(
            {
                "items": [serialize_document(document) for document in page],
                "limit": page_size,
                "offset": offset,
                "total": total,
            }
        ), 200

    @app.route("/data/<document_id>", methods=["GET", "DELETE"])
    def data_item(document_id):
        if not ObjectId.is_valid(document_id):
            return jsonify({"error": "document_id must be a valid MongoDB ObjectId."}), 400

        object_id = ObjectId(document_id)
        try:
            if request.method == "GET":
                document = documents.find_one({"_id": object_id})
                if document is None:
                    return jsonify({"error": "Document not found."}), 404
                return jsonify(serialize_document(document)), 200

            result = documents.delete_one({"_id": object_id})
        except PyMongoError:
            return database_error()

        if result.deleted_count == 0:
            return jsonify({"error": "Document not found."}), 404
        return jsonify({"status": "Data deleted", "id": document_id}), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
